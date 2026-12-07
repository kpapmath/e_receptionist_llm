"""Request pipeline: extract -> validate scope -> resolve places -> handler -> localized reply.

The model only proposes fields. This module decides what is allowed, resolves
names to catalog IDs, enforces the radius on every destination, and renders
every visitor-facing sentence from i18n templates.
"""

from __future__ import annotations

import logging
import math
import re
import threading
import time
from collections import OrderedDict
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import date, timedelta
from random import shuffle

from .catalog.models import Connection, Place, PlaceRoute, TravelMode
from .catalog.beaches import classify
from .catalog.establishments import classifications, effective_facts
from .catalog.repository import Catalog
from .config import Settings
from .costs import DEFAULT_ITEMS, estimate, is_shared, needs_party_size
from .freshness import hours_on, is_stale, price_usable
from .geo import geodesic_distance_m, on_island, within_radius
from .i18n import TEMPLATES, fmt_km, fmt_rating, t
from .llm import ExtractionError, IntentExtractor, boat_rental_in, category_in, event_kinds, mode_in
from . import monitor, personalize
from .maps import directions_url, photos_url
from .routing import Mode, Router, RouteResult, RouteUnavailable
from .schemas import (BrowseAction, ChatContext, ChatRequest, ChatResponse, CostLine, CostView, ExtractedRequest, MapLink,
                      RouteView, SourceRef)
from .text import contains_greek

log = logging.getLogger(__name__)
# The current request's follow-up choices. A context variable, not an attribute: one Guide
# serves concurrent requests, and each must see only its own guest's choices.
_PREFS: ContextVar[dict] = ContextVar("prefs", default={})

MAX_LIST = 6
NEEDS_PLACE = ("directions", "visit_details", "visit_cost")
HAS_HOURS = ("restaurant", "cafe", "bar", "attraction", "medical", "rental", "activity")
MAX_EVENTS = 8
MENU_IN_LIST = 2      # menu items shown on a list line
MENU_IN_DETAILS = 8   # menu items shown in a place's details
SERVICES = ("medical", "atm")  # practical services: listed by distance from the guest, not as sightseeing
ROAD_CACHE_MAX = 4096   # (origin, place) road distances kept in memory
ROAD_RETRY_S = 60       # after a routing failure, use straight-line distances for this long
STOP_RADIUS_M = 3000
AREA_RADIUS_M = 2000   # "restaurants in Platania": places within this distance of the named village/beach
AREA_CATEGORIES = ("village", "island", "beach")  # a guest within this distance of a line's end place can use that line
RATED = ("restaurant", "cafe", "bar", "dessert")  # listed by Google rating, best first; unrated ones follow by distance
OUTING_VISIT_MINUTES = {"beach": 60, "attraction": 45, "restaurant": 60, "cafe": 30, "bar": 60,
                        "trail": 90, "village": 45, "activity": 90}
OUTING_CANDIDATES = 6
OUTING_VARIETY = 3


@dataclass
class Origin:
    id: str
    name: str
    lat: float
    lon: float
    verified: bool


@dataclass
class Reply:
    kind: str = "answer"
    lines: list[str] = field(default_factory=list)
    speech: list[str] = field(default_factory=list)
    places: list[dict] = field(default_factory=list)
    route: RouteView | None = None
    cost: CostView | None = None
    source_ids: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    maps: list[MapLink] = field(default_factory=list)
    context: ChatContext = field(default_factory=ChatContext)
    followups: list[dict] = field(default_factory=list)
    emphasize_first_line: bool = False


_ABBREVIATIONS = ("χλμ", "μ", "τηλ", "π.χ", "κ.ά", "οδ", "km", "min", "st", "tel", "no", "approx", "e.g", "mt")


def fmt_duration(minutes: float, lang: str) -> str:
    """'45 min' under an hour and a half, '5 h 3 min' above (Greek: 'λεπτά', 'ώρ.')."""
    total = round(minutes)
    if total < 90:
        return t(lang, "dur_min", m=total)
    return t(lang, "dur_hours", h=total // 60, m=total % 60)


def first_sentence(text: str) -> str:
    """The first sentence of a description, not cut at abbreviations such as "χλμ." or "Tel."."""
    text = text.strip()
    for m in re.finditer(r"[.!;](?=\s+)", text):
        before = text[:m.start()].split()[-1].lower() if text[:m.start()].split() else ""
        if m.group() == "." and (before in _ABBREVIATIONS or (before[-1:].isdigit() and len(before) <= 3
                                                              and text[m.end():].lstrip()[:1].isdigit())):
            continue
        return text[:m.start()].rstrip()
    return text.rstrip(".;")


def _words(text: str) -> int:
    return len(text.split())


def fit_reading_time(lines: list[str], notes: list[str], max_words: int, more: str) -> list[str]:
    """Keep whole lines, in order, until the reply plus its notes would exceed max_words.

    The first line is always kept. When lines are dropped, `more` is appended so the
    guest knows where the rest is (the Google Maps link, or a follow-up question).
    """
    budget = max_words - sum(_words(n) for n in notes)
    if sum(_words(line) for line in lines) <= budget:
        return lines
    budget -= _words(more)
    out: list[str] = []
    used = 0
    for line in lines:
        w = _words(line)
        if out and used + w > budget:
            break
        out.append(line)
        used += w
    return out + [more]


class Guide:
    def __init__(self, settings: Settings, catalog: Catalog, extractor: IntentExtractor, router: Router,
                 today=date.today):
        self.s = settings
        self.catalog = catalog
        self.extractor = extractor
        self.router = router
        self.today = today
        c = settings.region.center
        self.center = (c.lat, c.lon)
        self.photos_dir = settings.resolve_path(settings.catalog.photos_dir)
        self._road_cache: OrderedDict[tuple, float] = OrderedDict()
        self._road_lock = threading.Lock()
        self._islands: list[tuple[float, float]] | None = None
        self._road_down_until = 0.0

    # -- helpers -----------------------------------------------------------
    def straight_km(self, place: Place) -> float:
        return geodesic_distance_m(self.center[0], self.center[1], place.lat, place.lon) / 1000.0

    def road_km(self, origin: Origin, place: Place) -> float | None:
        """Driving distance from the guest's origin to the place, or None when there is no road or no router."""
        return self.route_km(origin, place, "driving")

    def walk_km(self, origin: Origin, place: Place) -> float | None:
        """Distance along walking paths from the guest's origin, or None when there is no path or no router."""
        return self.route_km(origin, place, "walking")

    def route_km(self, origin: Origin, place: Place, mode: TravelMode) -> float | None:
        journey = self.journey(origin, place, mode)
        return journey.distance_km if journey else None

    def journey(self, origin: Origin, place: Place, mode: TravelMode) -> PlaceRoute | RouteResult | None:
        """Distance, time and (bicycle, walking) climb and slope from the origin to a place for one way of travelling.

        Journeys from the default origin come from the catalog (scripts/compute_routes.py), so they need
        no router; boats always leave from the Platania jetty. Other origins are routed live and cached."""
        if place.category == "island" or (self.on_island(place) and mode != "boat"):
            return None
        stored = self.catalog.route(self.s.origin.default.id if mode == "boat" else origin.id, place.id, mode)
        if stored is not None or mode == "boat":
            return stored
        key = (round(origin.lat, 5), round(origin.lon, 5), place.id, mode)
        with self._road_lock:
            if key in self._road_cache:
                self._road_cache.move_to_end(key)
                return self._road_cache[key]
            if time.monotonic() < self._road_down_until:
                return None
        t0 = time.perf_counter()
        try:
            extra = {"elevation": True} if mode == "bicycle" else {}
            result = self.router.route((origin.lat, origin.lon), place.route_point, mode, "en-GB", **extra)
            log.info("step 4 %s distance to=%s km=%.1f ms=%.0f", mode, place.id, result.distance_km,
                     (time.perf_counter() - t0) * 1000)
        except RouteUnavailable as exc:
            log.warning("road distance unavailable, using straight-line for %ss: %s", ROAD_RETRY_S, exc)
            with self._road_lock:
                self._road_down_until = time.monotonic() + ROAD_RETRY_S
            return None
        with self._road_lock:
            self._road_cache[key] = result
            while len(self._road_cache) > ROAD_CACHE_MAX:
                self._road_cache.popitem(last=False)
        return result

    def distance_text(self, origin: Origin, place: Place, lang: str, short: bool = False,
                      mode: TravelMode = "driving") -> str:
        """Road (or walking-path) distance where a route exists; across-the-sea or labelled straight-line otherwise.

        Bicycle distances add the climb and steepest stretch; motorbike and boat distances add the time."""
        straight = fmt_km(self.straight_km(place), lang)
        if place.category == "island" or self.on_island(place):
            return t(lang, "dist_sea", km=straight)
        if mode in ("bicycle", "motorbike", "boat"):
            j = self.journey(origin, place, mode)
            if j is None:
                return t(lang, "dist_straight", km=straight)
            km, minutes = fmt_km(j.distance_km, lang), round(j.duration_min)
            if mode == "boat":
                return t(lang, "dist_boat", km=km, min=minutes)
            if mode == "motorbike":
                return t(lang, "dist_moto", km=km, min=minutes)
            if j.ascent_m is None:
                return t(lang, "dist_bike", km=km, min=minutes)
            if j.max_slope_pct is None:
                return t(lang, "dist_bike_climb", km=km, min=minutes, up=round(j.ascent_m))
            return t(lang, "dist_bike_slope", km=km, min=minutes, up=round(j.ascent_m), slope=round(j.max_slope_pct))
        if mode == "walking":
            walk = self.walk_km(origin, place)
            if walk is None:
                return t(lang, "dist_walk_straight", km=straight)
            return t(lang, "dist_walk_short" if short else "dist_walk", km=fmt_km(walk, lang), origin=origin.name)
        if personalize.no_road(place):
            return t(lang, "dist_no_road", km=straight)
        road = self.road_km(origin, place)
        if road is None:
            return t(lang, "dist_straight", km=straight)
        return t(lang, "dist_road_short" if short else "dist_road", km=fmt_km(road, lang), origin=origin.name)

    def eligible(self, place: Place) -> bool:
        if place.category == "campsite":
            return False
        if place.category == "airport":
            return True  # travel hubs (Athens, Thessaloniki) are answered even beyond the area radius
        d = geodesic_distance_m(self.center[0], self.center[1], place.lat, place.lon)
        return within_radius(d, self.s.radius_m)

    def radius(self) -> str:
        return f"{self.s.region.radius_km:g}"

    def default_origin(self, lang: str) -> Origin:
        o = self.s.origin.default
        return Origin(o.id, o.name.get(lang) or o.name["en"], o.lat, o.lon, o.verified)

    def origin_from_place(self, p: Place, lang: str) -> Origin:
        lat, lon = p.route_point
        return Origin(p.id, p.name(lang), lat, lon, p.review_status == "reviewed")

    def map_link(self, origin: Origin, p: Place, lang: str, mode: str | None = None) -> MapLink:
        if p.category == "trail":
            return self.trail_links(origin, p, lang)[0]
        label = t(lang, f"maps_{'drive' if mode == 'driving' else 'walk'}", name=p.name(lang)) if mode in (
            "driving", "walking") else p.name(lang)
        return MapLink(label=label, url=directions_url((origin.lat, origin.lon), p.route_point, mode))

    def trail_links(self, origin: Origin, p: Place, lang: str, full: bool = False) -> list[MapLink]:
        """The trail itself as a walking route (start → turning point → end), else its trail map page.

        With `full`, also a driving link to the trailhead and the trail map page."""
        start = (p.lat, p.lon)
        end = (p.trail_end_lat, p.trail_end_lon) if p.trail_end_lat is not None else start
        via = (p.trail_via_lat, p.trail_via_lon) if p.trail_via_lat is not None else None
        links = []
        if end != start or via is not None:
            links.append(MapLink(label=t(lang, "trail_link_walk", name=p.name(lang)),
                                 url=directions_url(start, end, "walking", via)))
        if p.trail_url and (full or not links):
            links.append(MapLink(label=t(lang, "trail_link_map", name=p.name(lang)), url=p.trail_url))
        if full or not links:
            links.append(MapLink(label=t(lang, "trail_link_start", name=p.name(lang)),
                                 url=directions_url((origin.lat, origin.lon), p.route_point, "driving")))
        return links

    def photo_view(self, p: Place) -> dict | None:
        """The first catalog photo whose file is actually present, or None."""
        for ph in p.photos:
            if (self.photos_dir / ph.file).is_file():
                return {"url": f"/photos/{ph.file}", "credit": ph.credit, "license": ph.license,
                        "source_url": ph.source_url}
        return None

    def place_view(self, p: Place, lang: str, day: date | None = None) -> dict:
        view = {"id": p.id, "name": p.name(lang), "name_el": p.name_el, "category": p.category,
                "lat": p.lat, "lon": p.lon, "straight_line_km": round(self.straight_km(p), 1),
                "reviewed": p.review_status == "reviewed", "google_rating": p.google_rating,
                "google_reviews": p.google_reviews,
                "google_checked_on": p.google_checked_on.isoformat() if p.google_checked_on else None,
                "ratings": [r.model_dump(mode="json") for r in p.ratings],
                "photo": self.photo_view(p),
                "photos_url": photos_url(p.name_en.split(" (")[0])}
        if p.beach_profile:
            view["beach_facilities"] = classify(p.beach_profile, day or self.today(), self.today(), self.s.beaches)
        if p.establishment:
            facts = effective_facts(p.establishment, day or self.today(), self.today())
            relationships = []
            for link in p.establishment.relationships:
                target = self.catalog.get(link.place_id)
                if link.confidence >= .8 and target and self.eligible(target):
                    relationships.append(link.model_dump(mode="json"))
            view["establishment"] = {
                "categories": classifications(facts),
                "facts": {key: value.model_dump(mode="json") for key, value in facts.items()},
                "relationships": relationships,
            }
        if p.review_insight and p.review_insight.generated_at <= self.today() < p.review_insight.expires_at:
            view["review_insights"] = p.review_insight.model_dump(mode="json")
        return view

    def alt_name(self, p: Place, lang: str) -> str:
        return p.name_en if lang == "el" else p.name_el

    def resolve_language(self, req: ChatRequest, ex: ExtractedRequest) -> tuple[str, list[str]]:
        released = self.s.languages.released
        default = self.s.languages.default
        if req.language != "auto":
            lang = req.language
        elif contains_greek(req.message):
            lang = "el"
        else:
            lang = ex.language
        if lang not in released or lang not in TEMPLATES:
            return default, [t(default, "language_fallback")]
        return lang, []

    def pref_day(self, when: str) -> date:
        """The date a "Which day?" chip means: today, tomorrow, or the next Saturday/Sunday."""
        today = self.today()
        if when == "tomorrow":
            return today + timedelta(days=1)
        if when in ("saturday", "sunday"):
            target = 5 if when == "saturday" else 6
            return today + timedelta(days=(target - today.weekday()) % 7)
        return today

    def resolve_day(self, *candidates: str | None) -> date:
        for c in candidates:
            if c:
                try:
                    return date.fromisoformat(c)
                except ValueError:
                    continue
        return self.today()

    # -- entry point -------------------------------------------------------
    def chat(self, req: ChatRequest) -> ChatResponse:
        started = time.perf_counter()
        monitor.new_request_id()
        today = self.today()
        message = req.message.strip()
        if len(message) > self.s.server.max_message_chars:
            message = message[: self.s.server.max_message_chars]
        log.info("step 1 request language=%s origin=%s voice=%s prefs=%s chars=%d%s", req.language,
                 req.origin_id or "default", req.via_voice, personalize.clean(req.context.prefs) or "-",
                 len(message), f" text={message!r}" if self.s.monitoring.include_messages else "")
        t0 = time.perf_counter()
        try:
            ex = (ExtractedRequest(intent="visit_details") if req.browse and req.browse.place_id
                  else self.extractor.extract(message, today))
        except ExtractionError:
            log.warning("step 2 extract failed after %.0f ms", (time.perf_counter() - t0) * 1000)
            lang = req.language if req.language in self.s.languages.released else (
                "el" if contains_greek(message) else self.s.languages.default)
            return ChatResponse(language=lang, kind="error", text=t(lang, "error_parse"),
                                speech=t(lang, "error_parse"), context=req.context)
        log.info("step 2 extract by=%s intent=%s language=%s category=%s destination=%r origin=%r mode=%s "
                 "date=%s party=%s ms=%.0f", self.extractor.name, ex.intent, ex.language, ex.category,
                 ex.destination, ex.origin, ex.mode, ex.date, ex.party_size, (time.perf_counter() - t0) * 1000)
        lang, notes = self.resolve_language(req, ex)
        _PREFS.set(personalize.clean(req.context.prefs))
        try:
            reply = self.dispatch(req, ex, lang, message)
        except Exception:  # noqa: BLE001 - visitor gets a localized fallback, details go to the log
            log.exception("handler failed")
            reply = Reply(kind="error", lines=[t(lang, "error_dependency")])
        if not reply.followups:
            reply.followups = [personalize.topics(lang)]  # every answer offers a next step
        mixed = ex.has_unrelated_part and reply.kind not in ("refusal", "error")
        all_notes = notes + reply.notes + ([t(lang, "mixed_decline")] if mixed else [])
        more = t(lang, "more_in_maps" if reply.maps else "more_ask")
        reply.lines = fit_reading_time(reply.lines, all_notes, self.s.reply.max_words, more)
        if mixed:
            reply.lines.append(t(lang, "mixed_decline"))
            reply.speech.append(t(lang, "mixed_decline"))
        # Log the shape of the reply only: no message text, no coordinates.
        log.info("step 5 reply kind=%s lang=%s lines=%d places=%s maps=%d followups=%s route=%s ms=%.0f",
                 reply.kind, lang, len(reply.lines), ",".join(p["id"] for p in reply.places[:8]) or "-",
                 len(reply.maps), ",".join(f["id"] for f in reply.followups) or "-",
                 f"{reply.route.mode}:{reply.route.distance_km}km" if reply.route else "-",
                 (time.perf_counter() - started) * 1000)
        return ChatResponse(
            language=lang, kind=reply.kind, text="\n".join(reply.lines),
            emphasize_first_line=reply.emphasize_first_line,
            speech=" ".join(reply.speech or reply.lines[:1]), places=reply.places, route=reply.route,
            cost=reply.cost, sources=self.sources(reply.source_ids), maps=reply.maps, context=reply.context,
            followups=reply.followups,
            notes=notes + reply.notes,
        )

    def sources(self, ids: list[str]) -> list[SourceRef]:
        out, seen = [], set()
        for sid in ids:
            if sid in seen:
                continue
            seen.add(sid)
            s = self.catalog.source(sid)
            if s:
                out.append(SourceRef(title=s.title, url=s.url, checked_on=s.checked_on.isoformat()))
        return out

    # -- dispatch ----------------------------------------------------------
    def dispatch(self, req: ChatRequest, ex: ExtractedRequest, lang: str, message: str) -> Reply:
        ctx = req.context
        intent = ex.intent
        # Follow-up answers ("by car", "4 people") continue the pending question.
        if intent in ("unrelated", "unclear") and ctx.last_place_id and not ex.has_unrelated_part:
            if ex.mode:
                intent = "directions"
            elif ex.party_size:
                intent = "visit_cost"
        prefs = personalize.clean(ctx.prefs)
        if not ex.has_unrelated_part and boat_rental_in(message):
            if intent in ("recommend", "unclear", "unrelated") or (
                    intent == "directions" and ex.mode == "public_transport"):
                intent = "recommend"
                ex.category = "rental"
            if intent == "recommend":
                prefs.setdefault("rental_kind", ["boat"])
        beach_terms = personalize.beach_terms(message)
        venue_terms, dietary_terms = personalize.venue_terms(message)
        if message == t(lang, "start_dessert_send"):
            intent = "recommend"
            ex.category = "dessert"
            venue_terms = []
        if (beach_terms or venue_terms or dietary_terms) and not ex.has_unrelated_part:
            named = self.catalog.find_by_name(message)
            place_search = not named or all(match.place.category in ("village", "island") for match in named)
            if place_search and intent in ("recommend", "unclear", "unrelated"):
                intent = "recommend"
                if beach_terms and not venue_terms:
                    ex.category = "beach"
                    prefs.setdefault("beach_facility", beach_terms)
                elif venue_terms or dietary_terms:
                    topic = personalize.venue_topic(venue_terms)
                    if ex.category not in RATED or (venue_terms and ex.category == "restaurant") or topic == "dessert":
                        ex.category = topic or "restaurant"
                    if venue_terms:
                        prefs.setdefault("venue_features", venue_terms)
                    if dietary_terms:
                        prefs.setdefault("dietary", dietary_terms)
        party = ex.party_size or ctx.party_size or (int(prefs["party"][0]) if "party" in prefs else None)

        if intent == "unrelated":
            return Reply(kind="refusal", lines=[t(lang, "refusal", radius=self.radius())])
        if intent == "greeting":
            return Reply(lines=[t(lang, "greeting", guide=self.s.guide.name.get(lang, self.s.guide.name["en"]),
                                  radius=self.radius())])

        if intent == "outing":
            origin, origin_reply = self.default_origin(lang), None
        else:
            origin, origin_reply = self.resolve_origin(req, ex, lang, message)
        if origin_reply:
            return origin_reply

        if req.browse and req.browse.place_id:
            selected = self.catalog.get(req.browse.place_id)
            if selected is None or selected.category == "campsite":
                return Reply(kind="clarify", lines=[t(lang, "clarify_destination")], context=ctx)
            if not self.eligible(selected):
                return self.out_of_area(selected, lang)
            visit_date = req.browse.visit_date
            reply = self.details(selected, lang, origin, visit_date or self.resolve_day(None, req.date))
            reply.context = ChatContext(last_place_id=selected.id, party_size=party, prefs=prefs)
            return reply

        place: Place | None = None
        if ex.destination or intent in NEEDS_PLACE:
            place, reply = self.resolve_destination(ex, lang, message, origin)
            if reply:
                return reply
            if place is None and intent in NEEDS_PLACE and ctx.last_place_id:
                place = self.catalog.get(ctx.last_place_id)
                if place is not None and not self.eligible(place):
                    place = None

        day = self.resolve_day(ex.date, req.date)
        if not (ex.date or req.date) and "when" in prefs:
            day = self.pref_day(prefs["when"][0])
        nearest_line = None
        if intent == "directions" and place is None and ex.category:
            # "How do I get to the nearest ATM?": route to the closest open place of that category.
            ranked = self.ranked(ex.category, origin, day)
            if ranked:
                place = ranked[0]
                nearest_line = t(lang, "nearest_pick", category=t(lang, "cat_" + place.category), name=place.name(lang))
        # A mode chosen with a chip beats the model's guess ("How do I get to the airport?" came back as
        # public transport); words in the message itself ("by bus") still win over both.
        stated = mode_in(self.without_place_names(message))
        chosen = prefs["mode"][0] if intent == "directions" and "mode" in prefs else None
        mode = stated or chosen or ex.mode or ("driving" if place is not None and place.category == "medical" else None)
        new_ctx = ChatContext(last_place_id=place.id if place else ctx.last_place_id, party_size=party, prefs=prefs)

        area = None
        if intent in ("recommend", "unclear", "visit_details"):
            # Words in the message beat vague model labels: "ταβέρνες στον Λαύκο" came back as category
            # "village", "tell me about Lafkos" as "attraction".
            # A specific model label ("restaurant" for the misspelt "estaurants") is trusted.
            named_kind = category_in(message)
            vague = ex.category is None or ex.category in AREA_CATEGORIES or ex.category == "attraction"
            if vague and named_kind and named_kind not in ("village", "island"):
                ex.category = named_kind
            kind = ex.category if not vague or (named_kind and named_kind not in ("village", "island")) else None
            if kind:
                area = self.area_in(message, kind)
            elif place is not None and intent == "recommend":
                intent = "visit_details"  # a place named without any kind of place asked for
        if area is not None and origin.id == area.id and not req.origin_id:
            origin = self.default_origin(lang)  # "restaurants in Platania": Platania is the area, not the start
        if area is not None and place is not None and place.id == area.id:
            place = None
            intent = "recommend"
        if (intent == "recommend" and place is not None and ex.destination
                and (ex.category in (None, place.category) or place.category not in ("village", "island"))):
            # "Argo Restaurant description", "tell me about En Plo": one named place, not a list.
            # A village or island with another category ("restaurants in Milina") still means a list.
            intent = "visit_details"
        log.info("step 3 resolve intent=%s origin=%s place=%s area=%s category=%s mode=%s day=%s",
                 intent, origin.id, place.id if place else "-", area.id if area else "-", ex.category, mode, day)
        if intent in ("directions", "visit_cost") and place is not None and place.id == origin.id:
            return Reply(kind="clarify", lines=[t(lang, "same_place", name=place.name(lang))],
                         followups=[personalize.topics(lang)])
        if ex.category == "event" and (place is None or intent == "recommend"):
            reply = self.events_reply(lang, origin, day, event_kinds(message) or set(prefs.get("event_kind", [])),
                                      prefs)
        elif intent == "recommend" and ex.category:
            reply = self.recommend(ex.category, lang, origin, day, area, prefs, req.browse)
        elif intent == "outing":
            reply = self.outing(lang, origin, day, prefs, req.browse)
        elif intent == "directions":
            if place is None and mode == "public_transport":
                reply = self.transit_overview(lang, origin, day)
            elif place is None:
                reply = Reply(kind="clarify", lines=[t(lang, "clarify_destination")])
            else:
                reply = self.directions(place, mode, lang, origin, day)
                if nearest_line:
                    reply.lines.insert(0, nearest_line)
        elif intent == "visit_cost":
            if place is None:
                reply = Reply(kind="clarify", lines=[t(lang, "clarify_destination")])
            else:
                reply = self.cost(place, ex.cost_items, party, lang, day)
        elif place is not None:
            reply = self.details(place, lang, origin, day)
        elif ex.category:
            reply = self.recommend(ex.category, lang, origin, day, area, prefs, req.browse)
        else:
            reply = Reply(kind="clarify", lines=[t(lang, "clarify_generic")])
        if not origin.verified and reply.route is not None:
            reply.notes.append(t(lang, "origin_unverified"))
        if ex.category == "medical" or (place is not None and place.category == "medical"):
            reply.lines.insert(0, t(lang, "medical_emergency"))
        reply.context = new_ctx
        return reply

    # -- resolution --------------------------------------------------------
    def without_place_names(self, message: str) -> str:
        """The message with catalog place names removed ("Ferry Isle" must not read as "by ferry")."""
        for m in self.catalog.find_by_name(message):
            for alias in {m.alias, m.place.name_en, m.place.name_el}:
                message = re.sub(re.escape(alias), " ", message, flags=re.IGNORECASE)
        return message

    def named_in(self, name: str, message: str) -> bool:
        """True when a place called `name` is also named in the visitor's own message."""
        wanted = {m.place.id for m in self.catalog.find_by_name(name)}
        return bool(wanted & {m.place.id for m in self.catalog.find_by_name(message)})

    def resolve_origin(self, req: ChatRequest, ex: ExtractedRequest, lang: str,
                       message: str = "") -> tuple[Origin, Reply | None]:
        if req.origin_id and req.origin_id != self.s.origin.default.id:
            p = self.catalog.get(req.origin_id)
            if p is not None:
                return self.origin_from_place(p, lang), None
        if ex.origin and not self.named_in(ex.origin, message):
            ex.origin = None  # the model invented a starting point the visitor never mentioned
        if ex.origin:
            matches = self.catalog.find_by_name(ex.origin)
            if len(matches) == 1 or (matches and matches[0].score > matches[1].score):
                p = matches[0].place
                if p.category == "campsite" or p.id == self.s.origin.default.id:
                    return self.default_origin(lang), None
                return self.origin_from_place(p, lang), None
            if not matches:
                return self.default_origin(lang), Reply(
                    kind="clarify", lines=[t(lang, "clarify_origin", origin=ex.origin[:60])])
            options = ", ".join(m.place.name(lang) for m in matches[:4])
            return self.default_origin(lang), Reply(kind="clarify", lines=[t(lang, "clarify_which", options=options)])
        return self.default_origin(lang), None

    def resolve_destination(self, ex: ExtractedRequest, lang: str, message: str,
                            origin: Origin) -> tuple[Place | None, Reply | None]:
        matches = self.catalog.find_by_name(ex.destination) if ex.destination else []
        if not matches:
            # The model may paraphrase; fall back to names that appear in the message itself.
            matches = [m for m in self.catalog.find_by_name(message) if m.place.id != origin.id
                       and not (ex.origin and m.alias.casefold() == ex.origin.casefold())]
        matches = [m for m in matches if m.place.category != "campsite"]
        if not matches:
            if ex.destination and not ex.category:
                return None, Reply(kind="out_of_area", lines=[
                    t(lang, "not_found", name=ex.destination[:60], radius=self.radius())])
            return None, None
        top = [m for m in matches if m.score == matches[0].score]
        if len(top) > 1:
            options = ", ".join(f"{m.place.name(lang)} ({t(lang, 'cat_' + m.place.category)})" for m in top[:4])
            return None, Reply(kind="clarify", lines=[t(lang, "clarify_which", options=options)],
                               places=[self.place_view(m.place, lang) for m in top[:4]])
        place = top[0].place
        if not self.eligible(place):
            return None, self.out_of_area(place, lang)
        return place, None

    def out_of_area(self, place: Place, lang: str) -> Reply:
        lines = [t(lang, "out_of_area", name=place.name(lang), km=fmt_km(self.straight_km(place), lang),
                   radius=self.radius())]
        alts = sorted((p for p in self.catalog.by_category(place.category) if self.eligible(p)),
                      key=lambda p: geodesic_distance_m(place.lat, place.lon, p.lat, p.lon))
        if alts:
            a = alts[0]
            lines.append(t(lang, "out_of_area_alt", category=t(lang, "cat_" + a.category), alt=a.name(lang),
                           km=fmt_km(self.straight_km(a), lang)))
        return Reply(kind="out_of_area", lines=lines, places=[self.place_view(a, lang) for a in alts[:1]])

    def closures(self, place: Place, day: date, mode: str | None = None):
        return [n for n in self.catalog.notices_for(place.id, day)
                if n.kind == "closure" and (mode is None or mode in n.modes)]

    def period(self, n, lang: str) -> str:
        if n.valid_to:
            return t(lang, "period_range", start=n.valid_from.isoformat(), end=n.valid_to.isoformat())
        return t(lang, "period_open", start=n.valid_from.isoformat())

    # -- handlers ----------------------------------------------------------
    def ranked(self, category: str, origin: Origin, day: date) -> list[Place]:
        """Eligible places nearest first: by stored road distance from the camp where there is one (so the
        order matches the distances shown), otherwise straight-line."""
        candidates = [p for p in self.category_places(category, day)
                      if self.eligible(p) and not self.closures(p, day) and self.establishment_available(p, day)]

        def key(p: Place) -> tuple[bool, float]:
            straight = geodesic_distance_m(origin.lat, origin.lon, p.lat, p.lon) / 1000
            stored = self.catalog.route(origin.id, p.id, "driving") if origin.id == self.s.origin.default.id else None
            # places on an island (no road) after the mainland ones, unless the guest asked for islands
            return (category != "island" and self.on_island(p), stored.distance_km if stored else straight)

        return sorted(candidates, key=key)

    def on_island(self, place: Place) -> bool:
        """True for a place on Skiathos, Skopelos or Alonissos (near a catalog island), which no road reaches."""
        if place.category == "island":
            return True
        if self._islands is None:
            self._islands = [(p.lat, p.lon) for p in self.catalog.by_category("island")]
        return on_island(place.lat, place.lon, self._islands)

    def by_rating(self, places: list[Place]) -> list[Place]:
        """Highest valid rating first, more reviews breaking ties.

        Unrated places follow in distance order."""
        ratings = {p.id: self.rating_score(p) for p in places}
        return sorted(places, key=lambda p: ratings[p.id] or (-1, 0), reverse=True)

    def rating_score(self, p: Place) -> tuple[float, int] | None:
        insight = p.review_insight
        if insight and insight.generated_at <= self.today() < insight.expires_at and insight.mean_rating is not None:
            return insight.mean_rating, insight.rating_count
        return p.best_rating

    def short_description(self, p: Place, lang: str) -> str:
        """First sentence of the place's description for a one-line list entry; empty when there is none."""
        return first_sentence(p.description(lang) or "")

    def place_facts(self, p: Place, lang: str, day: date | None = None, walking: bool = False) -> str:
        """Rental kinds, trail figures and the contact phone, for list lines and details; empty when there are none.

        `walking`: the guest goes on foot, so a beach without establishments gets no road-conditions advice."""
        facts = self._place_facts(p, lang, day, walking)
        if p.phone:
            return ", ".join(x for x in (facts, t(lang, "phone_fact", phone=p.phone)) if x)
        return facts

    def _place_facts(self, p: Place, lang: str, day: date | None, walking: bool) -> str:
        if p.rental_kinds:
            return t(lang, "rents", kinds=", ".join(t(lang, "rent_" + k) for k in p.rental_kinds))
        if p.category == "beach":
            base = self.food_text(p, lang) if p.has_food else ("" if walking else t(lang, "beach_road_check"))
            if p.beach_profile:
                status = classify(p.beach_profile, day or self.today(), self.today(), self.s.beaches)
                labels = [t(lang, f"beach_attribute_{key}") for key in status["classes"]]
                if labels:
                    return " · ".join(x for x in (", ".join(labels), base) if x)
            return base
        parts = []
        if p.trail_km:
            parts.append(t(lang, "trail_km", km=fmt_km(p.trail_km, lang)))
        if p.trail_minutes:
            h, m = divmod(p.trail_minutes, 60)
            parts.append(t(lang, "trail_time", time=" ".join(x for x in (f"{h} h" if h else "", f"{m} min" if m else "") if x)))
        if p.trail_ascent_m:
            parts.append(t(lang, "trail_ascent", m=p.trail_ascent_m))
        if p.trail_difficulty:
            parts.append(t(lang, "difficulty_" + p.trail_difficulty))
        return ", ".join(parts)

    def place_source_ids(self, place: Place, day: date | None = None) -> list[str]:
        sources = [place.source_id, place.food_source_id, place.phone_source_id]
        sources.extend(venue.source_id for venue in map(self.catalog.get, place.food_places[:3]) if venue)
        if place.beach_profile:
            facts = classify(place.beach_profile, day or self.today(), self.today(), self.s.beaches)
            sources.extend(source for group in (facts["classes"], facts["facilities"])
                           for record in group.values() for source in record["sources"])
            for section in facts["sections"]:
                sources.extend(source for record in section["facilities"].values() for source in record["sources"])
        if place.establishment:
            facts = effective_facts(place.establishment, day or self.today(), self.today())
            sources.extend(record.source_id for record in facts.values())
            sources.extend(link.source_id for link in place.establishment.relationships if link.confidence >= .8)
        return [source for source in sources if source]

    def food_text(self, beach: Place, lang: str) -> str:
        """Shoreline establishments and nearby catalog restaurants."""
        names = [p.name(lang) for p in map(self.catalog.get, beach.food_places) if p is not None]
        items = names[:3] + [t(lang, "food_" + k) for k in beach.food_nearby]
        if len(names) > 3:
            items.append(t(lang, "food_more", n=len(names) - 3))
        return t(lang, "food_near", items=", ".join(items))

    def menu_item_text(self, mi, lang: str, bullet: bool = False) -> str:
        unit = f" ({mi.unit(lang)})" if mi.unit(lang) else ""
        if mi.price_eur is None:
            return t(lang, "menu_item_noprice", name=mi.name(lang)) if bullet else mi.name(lang)
        price = f"{mi.price_eur:.2f}".replace(".", ",") if lang == "el" else f"{mi.price_eur:.2f}"
        if bullet:
            return t(lang, "menu_item", name=mi.name(lang), unit=unit, price=price)
        return f"{mi.name(lang)}{unit} €{price}"

    def menu_short(self, p: Place, lang: str) -> str:
        """Two menu items for a list line: priced menu items first, else dishes from reviews."""
        priced = [m for m in p.menu if not m.from_reviews and m.section != "other"]
        if priced:
            return t(lang, "menu_short", items=", ".join(self.menu_item_text(m, lang) for m in priced[:MENU_IN_LIST]))
        mentioned = [m for m in p.menu if m.from_reviews]
        if mentioned:
            return t(lang, "menu_known_for", items=", ".join(m.name(lang) for m in mentioned[:MENU_IN_LIST + 1]))
        return ""

    def menu_lines(self, p: Place, lang: str) -> list[str]:
        official = [m for m in p.menu if not m.from_reviews]
        mentioned = [m for m in p.menu if m.from_reviews]
        lines = []
        if official:
            lines.append(t(lang, "menu_header", date=min(m.checked_on for m in official).isoformat()))
            lines += [self.menu_item_text(m, lang, bullet=True) for m in official[:MENU_IN_DETAILS]]
        if mentioned:
            lines.append(t(lang, "menu_reviews_header"))
            lines += [self.menu_item_text(m, lang, bullet=True) for m in mentioned[:MENU_IN_DETAILS]]
        return lines

    def rating_text(self, p: Place, lang: str) -> str:
        insight = p.review_insight
        if insight and insight.generated_at <= self.today() < insight.expires_at and insight.mean_rating is not None:
            return t(lang, "rating_other", rating=fmt_rating(insight.mean_rating, lang),
                     source=t(lang, "establishment_review_source"), count=insight.rating_count,
                     date=insight.generated_at.isoformat())
        if p.google_rating is not None:
            return t(lang, "rating", rating=fmt_rating(p.google_rating, lang), count=p.google_reviews or 0,
                     date=p.google_checked_on.isoformat())
        if p.ratings:
            r = p.ratings[0]
            return t(lang, "rating_other", rating=fmt_rating(r.out_of_5, lang), source=r.source,
                     count=r.count or 0, date=r.checked_on.isoformat())
        return t(lang, "rating_none")

    def area_in(self, message: str, category: str | None) -> Place | None:
        """The village, beach or island a list request is limited to ("restaurants in Platania", "beaches near Milina")."""
        if not category or category in ("village", "island") or category in SERVICES or category == "event":
            return None
        areas = ("village", "island") if category == "beach" else AREA_CATEGORIES
        matches = [m for m in self.catalog.find_by_name(message)
                   if m.place.category in areas and self.eligible(m.place)]
        return matches[0].place if matches else None

    def km_from(self, origin: Origin, mode: TravelMode = "driving"):
        """Route km from the guest's origin for this way of travelling; straight-line when no route distance is
        available (boats: no sea route means out of reach)."""
        def km(p: Place) -> float:
            road = self.route_km(origin, p, mode)
            if road is None and mode == "boat":
                return math.inf
            return road if road is not None else geodesic_distance_m(origin.lat, origin.lon, p.lat, p.lon) / 1000
        return km

    def personalise(self, topic: str, places: list[Place], prefs: dict, lang: str, origin: Origin,
                    day: date | None = None) -> tuple[list[Place], list[str], bool]:
        """Return the list, a filter message, and whether the list fell back to all places."""
        labels = personalize.chosen_labels(topic, prefs, lang)
        if not labels:
            return places, [], False
        day = day or self.today()
        mode = personalize.travel_mode(topic, prefs)
        if mode == "boat":  # only beaches with a sea route from the Platania jetty
            places = [p for p in places if self.journey(origin, p, "boat") is not None]
        kept = [p for p in places if personalize.matches(p, topic, prefs, self.km_from(origin, mode),
                                                         lambda b: self.beach_organised(b, day))]
        if kept:
            return kept, [t(lang, "personalized_for", choices=", ".join(labels))], False
        return places, [t(lang, "prefs_no_match", choices=", ".join(labels))], True

    def recommend(self, category: str, lang: str, origin: Origin, day: date, area: Place | None = None,
                  prefs: dict | None = None, browse: BrowseAction | None = None) -> Reply:
        prefs = prefs or {}
        browse = browse or BrowseAction()
        can_expand = not browse.wide and (area is not None or personalize.has_distance_limit(category, prefs))
        if browse.wide:
            area = None
            prefs = personalize.without_distance_limit(prefs)
        ranked = self.ranked(category, origin, day)
        boat_only = category == "rental" and prefs.get("rental_kind") == ["boat"]
        category_label = t(lang, "cats_boat_rental" if boat_only else "cats_" + category)
        if boat_only:
            ranked = [p for p in ranked if "boat" in p.rental_kinds]
        features = prefs.get("beach_facility", []) if category == "beach" else []
        venue_features = prefs.get("venue_features", []) if category in RATED else []
        diets = prefs.get("dietary", []) if category in RATED else []
        cuisines = prefs.get("cuisine", []) if category == "restaurant" else []
        if venue_features and category != "dessert":
            ranked = sorted((p for p in self.catalog.all_places() if p.establishment and self.eligible(p)
                             and not self.closures(p, day) and self.establishment_available(p, day)),
                            key=lambda p: geodesic_distance_m(origin.lat, origin.lon, p.lat, p.lon))
        venue_note: list[str] = []
        if venue_features or diets or cuisines:
            matching = [
                p for p in ranked
                if self.matches_establishment(p, venue_features, diets, cuisines, day, any_type=category == "dessert")
            ]
            if not matching and venue_features and not diets and not cuisines and category != "dessert":
                # e.g. "nightclub": none documented, so list the topic's places and say so
                venue_note = [t(lang, "venue_none", kinds=", ".join(
                    t(lang, f"establishment_{v}") for v in venue_features).lower(),
                    category=category_label.lower())]
                ranked = self.ranked(category, origin, day)
                venue_features = []
                prefs = {k: v for k, v in prefs.items() if k != "venue_features"}
            else:
                ranked = matching
        if features:
            ranked = [p for p in ranked if self.matches_beach_features(p, features, day)]
        soft_prefs = {key: values for key, values in prefs.items()
                      if key not in ("beach_facility", "venue_features", "dietary", "cuisine")}
        ranked, pref_lines, used_fallback = self.personalise(category, ranked, soft_prefs, lang, origin, day)
        mode = personalize.travel_mode(category, prefs)
        if mode != "driving":
            ranked = sorted(ranked, key=self.km_from(origin, mode))
        lead: list[str] = []
        if area is not None:
            radius = AREA_RADIUS_M * 1.5 if category == "beach" else AREA_RADIUS_M  # coves lie a little out of the village
            inside = [p for p in ranked
                      if geodesic_distance_m(area.lat, area.lon, p.lat, p.lon) <= radius]
            if inside or features or venue_features or diets or cuisines or category == "dessert":
                ranked = inside
            else:
                lead = [t(lang, "recommend_none_area", category=category_label.lower(),
                          area=area.name(lang))]
                area = None
        default_order = "distance" if category == "dessert" else "rating"
        order = prefs.get("order", [default_order])[0]
        rated = category in RATED and order == "rating" and any(self.rating_score(p) is not None for p in ranked)
        if rated:
            ranked = self.by_rating(ranked)
        if prefs.get("order") == ["distance"]:
            ranked = sorted(ranked, key=self.km_from(origin))
        if category == "airport":
            ranked = sorted(ranked, key=self.km_from(origin))  # by road: Thessaloniki is nearer than Athens
        last_page = max(0, (len(ranked) - 1) // MAX_LIST * MAX_LIST)
        offset = min(browse.offset // MAX_LIST * MAX_LIST, last_page)
        places = ranked[offset:offset + MAX_LIST]
        if not places:
            if boat_only:
                return Reply(kind="unavailable", lines=[t(lang, "recommend_none", category=category_label.lower())],
                             followups=personalize.followups(category, prefs, lang))
            if features or venue_features or diets or cuisines:
                options = personalize.followups(category, prefs, lang, self.venue_types(category, day))
                if can_expand:
                    options.append(personalize.browse_choices(lang, True, False))
                key = "beach_facilities_no_match" if features else "establishment_no_match"
                return Reply(kind="unavailable", lines=[t(lang, key)], followups=options)
            return Reply(lines=[t(lang, "recommend_none", category=category_label.lower())])
        if category != "dessert" and (venue_features or diets or cuisines):
            lines = [t(lang, "establishment_matches")]
        elif category in SERVICES:
            lines = [t(lang, "recommend_intro_near", category=category_label, origin=origin.name)]
        elif category == "airport":
            lines = [t(lang, "recommend_intro_airports", radius=self.radius())]
        elif area is not None:
            lines = [t(lang, "recommend_intro_area_rated" if rated else "recommend_intro_area",
                       category=category_label, area=area.name(lang))]
        elif rated:
            lines = [t(lang, "recommend_intro_rated", category=category_label, radius=self.radius())]
        else:
            lines = [t(lang, "recommend_intro", category=category_label, radius=self.radius())]
        lines[1:1] = venue_note  # after the title, before the list
        for p in places:
            line = "• " + t(lang, "place_line", name=p.name(lang), name_alt=self.alt_name(p, lang),
                            distance=self.distance_text(origin, p, lang, short=True, mode=mode))
            desc = self.short_description(p, lang)
            if desc:
                line += " — " + desc
            facts = self.place_facts(p, lang, day, walking=mode in ("walking", "boat"))
            if facts:
                line += " — " + facts
            if category not in RATED and p.ratings:  # beaches, sights...: shown when there is one
                line += " — " + self.rating_text(p, lang)
            if category in RATED:
                line += " — " + self.rating_text(p, lang)
                menu = self.menu_short(p, lang)
                if menu:
                    line += " — " + menu
            hs = hours_on(p.hours, day, self.today(), self.s.catalog.stale_after_days["hours"])
            if hs.state == "closed":
                line += " — " + t(lang, "hours_closed", date=day.isoformat())
            lines.append(line)
        if mode == "walking":
            lines.insert(1, t(lang, "distances_walk_from", origin=origin.name,
                              km=f"{personalize.WALK_ROUND_TRIP_MAX_KM:g}"))
        elif mode in ("bicycle", "motorbike", "boat"):
            lines.insert(1, t(lang, f"distances_{mode}_from", origin=origin.name))
        elif any(self.road_km(origin, p) is not None for p in places):
            lines.insert(1, t(lang, "distances_from", origin=origin.name))
        if offset:
            lines[0] = t(lang, "results_range", first=offset + 1, last=offset + len(places), total=len(ranked))
        summary = (lead + lines)[0] + " " + ", ".join(p.name(lang) for p in places[:3]) + "."
        if used_fallback:
            lines = pref_lines + lead + lines
            speech = pref_lines + [summary]
        else:
            lines = lead + lines + pref_lines
            speech = [summary]
        reply = Reply(lines=lines, speech=speech, emphasize_first_line=used_fallback,
                      places=[self.place_view(p, lang, day) for p in places],
                      source_ids=[source for p in places for source in self.place_source_ids(p, day)],
                      maps=[self.map_link(origin, p, lang, mode if mode in ("walking", "bicycle", "motorbike") else None)
                            for p in places])
        reply.followups = personalize.followups(category, prefs, lang, self.venue_types(category, day))
        if mode != "driving":
            reply.notes.append(t(lang, {"walking": "walk_beach_tips", "bicycle": "bike_tips", "motorbike": "moto_tips",
                                        "boat": "boat_tips"}[mode]))
        if mode == "boat":
            reply.notes += self.sea_taxi_contacts(lang)
        next_offset = offset + len(places)
        options = personalize.browse_choices(lang, can_expand, browse.wide, offset - MAX_LIST if offset else None,
                                             next_offset, len(ranked))
        if options["options"]:
            reply.followups.append(options)
        reply.followups.append(personalize.description_choices(places, lang))
        if category == "trail":
            reply.notes.append(t(lang, "trail_note"))
        if category in RATED and any(p.menu for p in places):
            reply.notes.append(t(lang, "menu_note"))
        if any(p.review_status != "reviewed" for p in places):
            reply.notes.append(t(lang, "unverified"))
        return reply

    def matches_beach_features(self, place: Place, features: list[str], day: date) -> bool:
        return set(features) <= self.beach_features(place, day)

    def beach_organised(self, place: Place, day: date) -> bool:
        """Umbrellas or sunbeds on the beach (dated evidence), or a beach bar or canteen."""
        return place.category == "beach" and personalize.is_organised(place, self.beach_features(place, day))

    def beach_features(self, place: Place, day: date) -> set[str]:
        """Facilities and classes the evidence confirms for this beach on this day."""
        known = {"food"} if place.food_source_id and "restaurant" in place.food_nearby else set()
        if place.beach_profile:
            status = classify(place.beach_profile, day, self.today(), self.s.beaches)
            known.update(status["classes"])
            known.update(key for key, record in status["facilities"].items() if record["value"] is True)
            for section in status["sections"]:
                if section["qualified"]:
                    known.update(key for key, record in section["facilities"].items()
                                 if record["value"] is True and key not in ("public_access", "guest_only"))
        return known

    def establishment_available(self, place: Place, day: date) -> bool:
        if not place.establishment:
            return True
        facts = effective_facts(place.establishment, day, self.today())
        status = facts.get("status:operation")
        if status and status.value in ("permanent_closed", "temporary_closed", "planned"):
            return False
        return hours_on(place.hours, day, self.today(), self.s.catalog.stale_after_days["hours"]).state != "closed"

    def category_places(self, category: str, day: date) -> list[Place]:
        if category != "dessert":
            return self.catalog.by_category(category)
        return [p for p in self.catalog.all_places()
                if self.matches_establishment(p, list(personalize.DESSERT_TYPES), [], [], day, any_type=True)]

    def venue_types(self, category: str, day: date) -> set[str]:
        """Establishment types (cocktail bar, beach bar, traditional tavern…) that eligible places of this
        category have, so the follow-up offers only choices that can find something."""
        found: set[str] = set()
        typed = 0
        for p in self.category_places(category, day):
            if p.establishment and self.eligible(p):
                typed += 1
                found.update(classifications(effective_facts(p.establishment, day, self.today())))
        return found if typed >= 2 else set()  # one documented place: the choice cannot narrow anything

    def matches_establishment(self, place: Place, features: list[str], diets: list[str],
                              cuisines: list[str], day: date, *, any_type: bool = False) -> bool:
        if not place.establishment:
            return False
        facts = effective_facts(place.establishment, day, self.today())
        confirmed = {key for key, fact in facts.items() if fact.value is True}
        kinds = set(classifications(facts))
        types_match = bool(kinds.intersection(features)) if any_type and features else set(features) <= kinds
        return (types_match
                and all(f"diet:{diet}" in confirmed for diet in diets)
                and (not cuisines or any(f"cuisine:{cuisine}" in confirmed for cuisine in cuisines)))

    def events_reply(self, lang: str, origin: Origin, day: date, kinds: set[str] | None = None,
                     prefs: dict | None = None) -> Reply:
        """Upcoming events in date order, each with its place's road distance and a Google Maps link."""
        upcoming = []
        when = (prefs or {}).get("event_when", ["any"])[0]
        for e in self.catalog.events():
            if kinds and e.kind not in kinds:
                continue
            nxt = e.next_dates(day)
            if nxt and when == "soon" and (nxt[0] - day).days > 30:
                continue
            if nxt and when == "summer" and not (nxt[0].month in (6, 7, 8, 9) and (nxt[0] - day).days <= 366):
                continue
            place = self.catalog.get(e.place_id)
            dates = e.next_dates(day)
            if place is None or dates is None or not self.eligible(place):
                continue
            upcoming.append((dates, e, place))
        upcoming.sort(key=lambda x: (x[0][0], x[1].id))
        upcoming = upcoming[:MAX_EVENTS]
        if not upcoming:
            return Reply(lines=[t(lang, "events_none", date=day.isoformat())],
                         followups=personalize.followups("event", {"event_kind": sorted(kinds or [])}, lang))
        lines = [t(lang, "events_intro", date=day.isoformat())]
        for (start, end), e, place in upcoming:
            when = e.when(lang)
            if not when and not e.date_confirmed:
                # Listed where it usually falls, but no projected date: weekdays shift every year.
                when = t(lang, "event_expected", year=start.year, last=e.start.isoformat())
            elif not when:
                when = start.isoformat() if end == start else f"{start.isoformat()} – {end.isoformat()}"
            line = t(lang, "event_line", when=when, name=e.name(lang), place=place.name(lang),
                     distance=self.distance_text(origin, place, lang, short=True))
            desc = (e.description(lang) or "").strip()
            if desc and e.kind != "festival":  # festival descriptions are all alike: keep lines short
                line += " — " + first_sentence(desc)
            lines.append(line)
        lines.append(t(lang, "events_directions"))
        places = list({p.id: p for _d, _e, p in upcoming}.values())
        reply = Reply(lines=lines, speech=lines[:2], places=[self.place_view(p, lang) for p in places],
                      source_ids=list(dict.fromkeys(e.source_id for _d, e, _p in upcoming)),
                      maps=[self.map_link(origin, p, lang) for p in places])
        reply.notes.append(t(lang, "events_note"))
        reply.followups = personalize.followups(
            "event", {"event_kind": sorted(kinds or []), **({"event_when": [when]} if when != "any" else {})}, lang)
        if any(e.review_status != "reviewed" for _d, e, _p in upcoming):
            reply.notes.append(t(lang, "unverified"))
        return reply

    def outing(self, lang: str, origin: Origin, day: date, prefs: dict | None = None,
               browse: BrowseAction | None = None) -> Reply:
        prefs = prefs or {}
        wide = browse is not None and browse.wide
        distance = prefs.get("outing_distance", prefs.get("distance", ["any"]))[0]
        default_mode = "walking" if distance == "walk" else "driving"
        mode: Mode = "walking" if prefs.get("outing_mode", [default_mode]) == ["walking"] else "driving"
        low_km, high_km = personalize.outing_distance_band(distance)
        if wide or mode == "walking":
            low_km = 0.0
        limit = None if wide else (personalize.WALK_KM if mode == "walking" else high_km)
        first_distance = prefs.get("outing_first_stop", ["any"])[0]
        first_limit = None if first_distance == "any" else int(first_distance)
        hours = int(prefs.get("outing_hours", ["6"])[0])
        target = int(prefs.get("outing_stops", ["3"])[0])
        interests = prefs.get("interests", [])
        nightlife = "nightlife" in interests
        chosen = list(dict.fromkeys(personalize.INTEREST_CATEGORY[i] for i in interests))
        categories = chosen or ["beach", "attraction", "restaurant", "cafe"]
        start = (origin.lat, origin.lon)
        today = self.today()

        def candidate(p: Place) -> bool:
            hours_status = hours_on(p.hours, day, today, self.s.catalog.stale_after_days["hours"])
            if nightlife and p.category == "bar" and hours_status.opens and hours_status.closes:
                if hours_status.opens < hours_status.closes <= "20:00":
                    return False
            return (p.id != origin.id and self.is_outing_stop(p) and not self.closures(p, day, mode)
                    and (mode == "walking" or not personalize.no_road(p))
                    and (limit is None or geodesic_distance_m(*start, *p.route_point) <= limit * 1000)
                    and (not low_km or geodesic_distance_m(*start, *p.route_point) >= low_km * 1000)
                    and hours_status.state != "closed" and self.establishment_available(p, day))

        candidates = {
            cat: [p for p in self.catalog.by_category(cat) if candidate(p)] for cat in categories if cat != "island"
        }
        island_options = self.ranked("island", origin, day)[:OUTING_VARIETY] if "island" in categories else []
        shuffle(island_options)
        islands = island_options[:2]
        has_candidates = any(candidates.values())
        can_route = has_candidates and self.router.available()
        stops, total, home = (
            self.plan_outing(start, candidates, mode, limit, hours * 60, target, first_limit)
            if can_route else ([], 0, None))
        shown_prefs = {**prefs, "outing_mode": [mode]}
        if wide or mode == "walking" or distance == "walk":
            shown_prefs = personalize.without_distance_limit(shown_prefs)
        followups = personalize.followups("outing", shown_prefs, lang)
        search_options = personalize.browse_choices(lang, not wide and limit is not None, wide)
        if stops or islands:
            search_options["options"].append({"id": "another_outing", "label": t(lang, "fu_another_outing"),
                                               "browse": {"wide": wide}})
        if search_options["options"]:
            followups.append(search_options)
        lines, maps = [], []
        if stops and home is not None:
            lines.append(t(lang, "outing_plan", origin=origin.name, date=day.isoformat(),
                           duration=fmt_duration(total, lang), mode=t(lang, f"mode_{mode}_lc")))
            previous, from_name = start, origin.name
            for place, visit, leg in stops:
                name = place.name(lang)
                label = f"{from_name} → {name}"
                category = t(lang, "cat_" + place.category)
                distance = self.outing_leg_distance(leg, lang)
                times = t(lang, "outing_stop_time", visit=fmt_duration(visit, lang),
                          travel=fmt_duration(leg.duration_min, lang))
                lines.append(f"• {label} ({category}) · {distance} · {times}")
                if place.category == "beach" and not place.has_food:
                    lines.append(t(lang, "beach_road_check") + ".")
                maps.append(MapLink(label=label, url=directions_url(previous, place.route_point, mode)))
                previous, from_name = place.route_point, name
            label = f"{from_name} → {origin.name}"
            lines.append(f"• {label} · {self.outing_leg_distance(home, lang)} · "
                         f"{fmt_duration(home.duration_min, lang)} · {t(lang, 'outing_return_link')}")
            maps.append(MapLink(label=label, url=directions_url(previous, start, mode)))
        elif first_limit is not None and can_route:
            lines.append(t(lang, "outing_first_stop_unavailable"))
        elif categories != ["island"] or not islands:
            lines.append(t(lang, "outing_no_routes" if has_candidates and not can_route
                           else "outing_no_fit", hours=hours))
        if stops and len(stops) < target:
            lines.append(t(lang, "outing_fewer_stops", count=len(stops), requested=target))
        if islands:
            lines.append(t(lang, "outing_island_options", islands=", ".join(p.name(lang) for p in islands)))
        labels = personalize.chosen_labels("outing", shown_prefs, lang)
        if labels and (stops or islands):
            lines.append(t(lang, "personalized_for", choices=", ".join(labels)))
        places = [place for place, _, _ in stops] + islands
        if places:
            followups.append(personalize.description_choices(places, lang, day))
        notes = [t(lang, "outing_estimate_note")] if stops else []
        if nightlife and any(p.category == "bar" for p in places):
            notes.append(t(lang, "outing_nightlife_note"))
        if any(p.review_status != "reviewed" for p in places):
            notes.append(t(lang, "unverified"))
        return Reply(kind="answer" if places else "unavailable", lines=lines, notes=notes, maps=maps,
                     places=[self.place_view(p, lang) for p in places], followups=followups,
                     source_ids=[source for p in places for source in self.place_source_ids(p)])

    def outing_leg_distance(self, leg: RouteResult, lang: str) -> str:
        km = fmt_km(leg.distance_km, lang)
        return t(lang, "dist_road_short", km=km) if leg.mode == "driving" else f"{km} km"

    def is_outing_stop(self, place: Place) -> bool:
        return place.category in OUTING_VISIT_MINUTES and self.eligible(place)

    def plan_outing(self, start: tuple[float, float], candidates: dict[str, list[Place]], mode: Mode,
                    limit: float | None, budget: int, target: int, first_limit: int | None = None
                    ) -> tuple[list[tuple[Place, int, RouteResult]], float, RouteResult | None]:
        routes: dict[tuple[tuple[float, float], tuple[float, float]], RouteResult | None] = {}

        def route(a: tuple[float, float], b: tuple[float, float]) -> RouteResult | None:
            if a == b:
                return RouteResult(mode, 0, 0)
            if (a, b) not in routes:
                try:
                    routes[a, b] = self.router.route(a, b, mode, "en-GB")
                except RouteUnavailable:
                    routes[a, b] = None
            return routes[a, b]

        def assemble(vary: bool) -> tuple[list[tuple[Place, int, RouteResult]], float, RouteResult | None]:
            stops: list[tuple[Place, int, RouteResult]] = []
            visited: set[str] = set()
            current, elapsed, return_leg = start, 0.0, None
            while len(stops) < target:
                before = len(stops)
                for places in candidates.values():
                    first_cap = first_limit if not stops else None
                    nearest = sorted((p for p in places if p.id not in visited
                                      and (first_cap is None or geodesic_distance_m(*start, *p.route_point)
                                           <= first_cap * 1000)),
                                     key=lambda p: geodesic_distance_m(*current, *p.route_point))
                    options = nearest[:OUTING_CANDIDATES]
                    if vary and len(options) > 1:
                        nearby = options[:OUTING_VARIETY]
                        shuffle(nearby)
                        options[:OUTING_VARIETY] = nearby
                    for place in options:
                        dest = place.route_point
                        if limit is not None:
                            outbound = route(start, dest)
                            if outbound is None or outbound.distance_km > limit:
                                continue
                        leg = route(current, dest)
                        if leg is None or (first_cap is not None and leg.distance_km > first_cap):
                            continue
                        home = route(dest, start)
                        if home is None:
                            continue
                        visit = place.trail_minutes or OUTING_VISIT_MINUTES[place.category]
                        if place.category == "trail" and place.trail_end_lat is not None:
                            if (place.trail_end_lat, place.trail_end_lon) != (place.lat, place.lon):
                                visit *= 2  # Allow time to retrace a point-to-point trail to the starting point.
                        if elapsed + leg.duration_min + visit + home.duration_min > budget:
                            continue
                        stops.append((place, visit, leg))
                        visited.add(place.id)
                        current, return_leg = dest, home
                        elapsed += leg.duration_min + visit
                        break
                    if len(stops) == target:
                        break
                if len(stops) == before:
                    break
            return stops, elapsed + (return_leg.duration_min if return_leg else 0), return_leg

        varied = assemble(vary=True)
        if len(varied[0]) < target:
            # Try nearest-first with the same route cache if variation left the plan short.
            nearest = assemble(vary=False)
            if len(nearest[0]) > len(varied[0]):
                return nearest
        return varied

    def island_access(self, place: Place, lang: str) -> str:
        how = place.getting_there(lang)
        return t(lang, "island_how", how=how) if how else t(lang, "island_how_unknown")

    # -- public transport --------------------------------------------------
    def stop_near(self, lat: float, lon: float) -> Place | None:
        """The closest place served by a bus or boat line, if one is within STOP_RADIUS_M."""
        best: tuple[float, Place] | None = None
        ends = {pid for c in self.catalog.connections() for pid in (c.from_id, c.to_id)}
        for pid in ends:
            p = self.catalog.get(pid)
            if p is None:
                continue
            d = geodesic_distance_m(lat, lon, p.lat, p.lon)
            if d <= STOP_RADIUS_M and (best is None or d < best[0]):
                best = (d, p)
        return best[1] if best else None

    def stop_for_place(self, place: Place) -> Place | None:
        if any(c.serves(place.id) for c in self.catalog.connections()):
            return place
        return self.stop_near(*place.route_point)

    def connection_lines(self, c: Connection, lang: str, day: date, brief: bool = False) -> list[str]:
        a, b = self.catalog.get(c.from_id), self.catalog.get(c.to_id)
        a_name, b_name = (a.name(lang) if a else c.from_id), (b.name(lang) if b else c.to_id)
        if c.duration_min and c.duration_max and c.duration_max != c.duration_min:
            duration = t(lang, "transit_duration", low=c.duration_min, high=c.duration_max)
        elif c.duration_min:
            duration = t(lang, "transit_duration_one", low=c.duration_min)
        else:
            duration = ""
        lines = [t(lang, "transit_line", mode=t(lang, "transit_mode_" + c.mode), a=a_name, b=b_name,
                   operator=f" ({c.operator})" if c.operator else "", duration=duration)]
        if brief:
            return lines
        weekday = (TEMPLATES.get(lang) or TEMPLATES["en"])["weekdays"].split(",")[day.weekday()]
        if c.timetables:
            tt = c.timetable_on(day)
            if tt:
                none = t(lang, "transit_no_departures")
                lines.append(t(lang, "transit_times", weekday=weekday, date=day.isoformat(), a=a_name, b=b_name,
                               out=", ".join(tt.outbound) or none, back=", ".join(tt.inbound) or none))
            elif any(x.covers(day) for x in c.timetables):
                lines.append(t(lang, "transit_no_service", weekday=weekday, date=day.isoformat()))
            else:
                lines.append(t(lang, "transit_no_timetable", date=day.isoformat()))
        lines.append("  " + c.summary(lang))
        if c.phone:
            lines.append(t(lang, "transit_phone", phone=c.phone))
        return lines

    def sea_taxi_contacts(self, lang: str) -> list[str]:
        """Sea taxis with a published phone that call within 3 km of the camp (Platania), for boat answers."""
        home = self.s.origin.default

        def near_camp(place_id: str) -> bool:
            p = self.catalog.get(place_id)
            return p is not None and geodesic_distance_m(home.lat, home.lon, p.lat, p.lon) <= 3000

        return [t(lang, "sea_taxi_contact", operator=c.operator or t(lang, "transit_mode_sea_taxi"), phone=c.phone)
                for c in self.catalog.connections()
                if c.mode == "sea_taxi" and c.phone and (near_camp(c.from_id) or near_camp(c.to_id))]

    def transit_reply(self, lines: list[str], used: list[Connection], lang: str, places: list[Place]) -> Reply:
        reply = Reply(lines=lines, speech=lines[:2], places=[self.place_view(p, lang) for p in places],
                      source_ids=list(dict.fromkeys(c.source_id for c in used)))
        if used:
            reply.followups = personalize.followups("transit", _PREFS.get(), lang)
        if used:
            reply.notes.append(t(lang, "transit_caveat"))
        if any(c.review_status != "reviewed" for c in used):
            reply.notes.append(t(lang, "unverified"))
        return reply

    def transit(self, place: Place, lang: str, origin: Origin, day: date, intro: list[str] | None = None) -> Reply:
        """Bus and boat options from the guest's stop to `place`: direct lines, then one change."""
        conns = self.catalog.connections()
        dest = self.stop_for_place(place)
        start = self.stop_near(origin.lat, origin.lon)
        lines = list(intro or []) + [t(lang, "transit_header", origin=origin.name, destination=place.name(lang))]
        to_dest = [c for c in conns if dest is not None and c.serves(dest.id)]
        if not to_dest:
            lines.append(t(lang, "transit_none", destination=place.name(lang)))
            return self.transit_reply(lines, [], lang, [place])
        used: list[Connection] = []
        if start is not None and start.id == dest.id and place.id != start.id:
            lines.append(t(lang, "transit_local", destination=place.name(lang)))
            return self.transit_reply(lines, [], lang, [place])
        if start is None or start.id == dest.id:
            for c in to_dest:
                lines += self.connection_lines(c, lang, day)
            return self.transit_reply(lines, to_dest, lang, [place])
        direct = [c for c in to_dest if c.serves(start.id)]
        if direct:
            lines.append(t(lang, "transit_direct"))
            for c in direct:
                lines += self.connection_lines(c, lang, day)
            used += direct
        by_hub: dict[str, list[Connection]] = {}
        for c in to_dest:
            if c not in direct:
                by_hub.setdefault(c.other_end(dest.id), []).append(c)
        for hub_id, second in by_hub.items():
            hub = self.catalog.get(hub_id)
            if hub is None or hub.category == "island":
                continue  # change on the mainland only, never via an island
            first = [c for c in conns if c.serves(start.id) and c.serves(hub_id)]
            if not first:
                continue
            lines.append(t(lang, "transit_change", hub=hub.name(lang)))
            for c in first + second:
                lines += self.connection_lines(c, lang, day)
            used += first + second
        if not used:  # lines reach the destination, but none links up with the guest's stop
            for c in to_dest:
                lines += self.connection_lines(c, lang, day)
            used = to_dest
        return self.transit_reply(lines, used, lang, [place])

    def transit_overview(self, lang: str, origin: Origin, day: date) -> Reply:
        conns = self.catalog.connections()
        if not conns:
            return Reply(kind="clarify", lines=[t(lang, "clarify_destination")])
        start = self.stop_near(origin.lat, origin.lon)
        mine = [c for c in conns if start is not None and c.serves(start.id)]
        lines = [t(lang, "transit_overview", origin=origin.name)]
        for c in mine:
            lines += self.connection_lines(c, lang, day)
        others = [c for c in conns if c not in mine]
        if others:
            lines.append(t(lang, "transit_others"))
            for c in others:
                lines += self.connection_lines(c, lang, day, brief=True)
        return self.transit_reply(lines, mine or others, lang, [])

    def directions(self, place: Place, mode: str | None, lang: str, origin: Origin, day: date) -> Reply:
        reply = self._directions(place, mode, lang, origin, day)
        if place.category == "beach" and not place.has_food:
            reply.notes.append(t(lang, "beach_road_check") + ".")
        if not reply.followups:
            reply.followups = personalize.followups("directions", {"mode": [mode]} if mode else {}, lang)
        if reply.kind == "answer":
            reply.followups.append(personalize.description_choices([place], lang))
        return reply

    def _directions(self, place: Place, mode: str | None, lang: str, origin: Origin, day: date) -> Reply:
        has_lines = any(c.serves(place.id) for c in self.catalog.connections())
        if place.category == "island" and mode == "driving":
            ferry = next((c for c in self.catalog.connections() if c.mode == "ferry" and c.serves(place.id)), None)
            port = self.catalog.get(ferry.other_end(place.id)) if ferry else None
            if port is not None:
                reply = self._directions(port, "driving", lang, origin, day)
                crossing = t(lang, "transit_duration", low=ferry.duration_min, high=ferry.duration_max).lstrip(", ") \
                    if ferry.duration_min and ferry.duration_max else ""
                reply.lines[:0] = [t(lang, "island_no_road", name=place.name(lang), origin=origin.name),
                                   t(lang, "island_by_car", name=place.name(lang), port=port.name(lang),
                                     crossing=crossing)]
                reply.speech = reply.lines[:2]
                return reply
        if place.category == "island" and (has_lines or mode == "public_transport"):
            intro = [t(lang, "island_no_road", name=place.name(lang), origin=origin.name)]
            return self.transit(place, lang, origin, day, intro)
        if mode == "public_transport":
            return self.transit(place, lang, origin, day)
        if place.category == "island":
            # No road or footpath reaches an island: explain the boat connections instead of routing.
            lines = [t(lang, "island_no_road", name=place.name(lang), origin=origin.name),
                     self.island_access(place, lang)]
            reply = Reply(lines=lines, speech=lines[:2], places=[self.place_view(place, lang)],
                          source_ids=[place.source_id] if place.source_id else [])
            if place.review_status != "reviewed":
                reply.notes.append(t(lang, "unverified"))
            return reply
        if mode is None:
            return Reply(kind="clarify", lines=[t(lang, "clarify_mode", name=place.name(lang))])
        mode_lc = t(lang, f"mode_{mode}_lc")
        closed = self.closures(place, day, mode)
        if closed:
            n = closed[0]
            return Reply(kind="unavailable",
                         lines=[t(lang, "route_closed", title=n.title(lang), period=self.period(n, lang), mode=mode_lc)],
                         places=[self.place_view(place, lang)], source_ids=[n.source_id])
        dest = place.route_point
        locale = self.s.languages.route_locales.get(lang, "en-GB")
        straight = fmt_km(self.straight_km(place), lang)
        t0 = time.perf_counter()
        try:
            r = self.router.route((origin.lat, origin.lon), dest, mode, locale)
            log.info("step 4 route to=%s mode=%s km=%.1f min=%.0f steps=%d ms=%.0f", place.id, mode, r.distance_km,
                     r.duration_min, len(r.steps), (time.perf_counter() - t0) * 1000)
        except RouteUnavailable as exc:
            log.warning("step 4 route to=%s mode=%s unavailable: %s", place.id, mode, exc)
            return Reply(kind="unavailable", lines=[
                t(lang, "route_unavailable", mode=mode_lc, name=place.name(lang), lat=f"{dest[0]:.5f}",
                  lon=f"{dest[1]:.5f}", name_el=place.name_el),
                t(lang, "route_straight", radius=self.radius(), km=straight),
            ], places=[self.place_view(place, lang)], maps=[self.map_link(origin, place, lang, mode)])
        header = t(lang, "route_header", mode=t(lang, f"mode_{mode}"), origin=origin.name, destination=place.name(lang),
                   km=fmt_km(r.distance_km, lang), duration=fmt_duration(r.duration_min, lang))
        lines = [header, t(lang, "route_straight", radius=self.radius(), km=straight)]
        if r.steps:
            lines.append(t(lang, "route_steps"))
            lines += [f"{i}. {s}" for i, s in enumerate(r.steps, 1)]
        if place.access_kind:
            lines.append(t(lang, "route_end", access=t(lang, "access_" + place.access_kind)))
        view = RouteView(mode=mode, origin=origin.name, destination=place.name(lang),
                         distance_km=round(r.distance_km, 1), duration_min=round(r.duration_min),
                         straight_line_km=round(self.straight_km(place), 1), steps=r.steps)
        return Reply(lines=lines, speech=[header], route=view, places=[self.place_view(place, lang)],
                     source_ids=[place.source_id] if place.source_id else [],
                     maps=[self.map_link(origin, place, lang, mode)])

    def journey_lines(self, origin: Origin, place: Place, lang: str) -> list[str]:
        """Every stored way of getting to a beach from the origin: motorbike, bicycle (climb, slope), on foot, boat."""
        items = [self.distance_text(origin, place, lang, short=True, mode=m)
                 for m in ("motorbike", "bicycle", "walking", "boat")
                 if self.catalog.route(self.s.origin.default.id if m == "boat" else origin.id, place.id, m)]
        return [t(lang, "journeys_header", origin=origin.name)] + [f"• {x}" for x in items] if items else []

    def details(self, place: Place, lang: str, origin: Origin, day: date) -> Reply:
        lines = [t(lang, "details_header", name=place.name(lang), name_alt=self.alt_name(place, lang),
                   category=t(lang, "cat_" + place.category), distance=self.distance_text(origin, place, lang))]
        desc = place.description(lang)
        if desc:
            lines.append(desc)
        if place.category == "island":
            lines.append(self.island_access(place, lang))
        facts = self.place_facts(place, lang, day)
        if facts:
            lines.append(facts[:1].upper() + facts[1:] + ".")
        if place.category == "beach":
            lines += self.journey_lines(origin, place, lang)
        if place.category in RATED or place.ratings:
            rt = self.rating_text(place, lang)
            lines.append(rt[:1].upper() + rt[1:] + ".")
        if place.category in RATED:
            lines += self.menu_lines(place, lang)
        source_ids = self.place_source_ids(place, day)
        today = self.today()
        hs = hours_on(place.hours, day, today, self.s.catalog.stale_after_days["hours"])
        if hs.state == "open":
            closing_times = ", ".join([hs.closes or "", *[f"{start}–{end}" for start, end in hs.additional_periods]])
            lines.append(t(lang, "hours_open", date=day.isoformat(), opens=hs.opens, closes=closing_times))
        elif hs.state == "closed":
            lines.append(t(lang, "hours_closed", date=day.isoformat()))
        elif place.category in HAS_HOURS or place.hours:
            lines.append(t(lang, "hours_unknown", date=day.isoformat()))
            if hs.checked_on:
                lines.append(t(lang, "stale", date=hs.checked_on.isoformat()))
        if hs.source_id:
            source_ids.append(hs.source_id)
        for n in self.catalog.notices_for(place.id, day):
            lines.append(t(lang, "notice", title=n.title(lang), period=self.period(n, lang)))
            source_ids.append(n.source_id)
        if place.accessibility:
            lines.append(place.accessibility)
        if place.seasonality:
            lines.append(place.seasonality)
        maps = self.trail_links(origin, place, lang, full=True) if place.category == "trail" else [
            self.map_link(origin, place, lang)]
        if place.beach_profile:
            result = classify(place.beach_profile, day, today, self.s.beaches)
            verified = [t(lang, f"beach_attribute_{key}") for key, record in result["facilities"].items()
                        if record["value"] is True]
            if verified:
                lines.append(t(lang, "beach_verified_facilities", items=", ".join(verified)))
            for section, record in zip(place.beach_profile.sections, result["sections"]):
                if record["qualified"]:
                    name = section.name_el if lang == "el" else section.name_en
                    lines.append(t(lang, "beach_section", name=name, kind=t(lang, f"beach_attribute_{section.kind}")))
                    access = section.access_el if lang == "el" else section.access_en
                    lines.append(access or t(lang, "beach_section_access_unknown"))
                    venue = self.catalog.get(section.venue_id) if section.venue_id else None
                    if venue and self.eligible(venue):
                        maps.append(self.map_link(origin, venue, lang))
        if place.establishment:
            localized = place.establishment.descriptions.get(lang)
            if localized and localized != desc:
                lines.append(localized)
            facts = effective_facts(place.establishment, day, today)
            diets = [t(lang, f"establishment_{key[5:]}") for key, fact in facts.items()
                     if key.startswith("diet:") and fact.value is True]
            if diets:
                lines.append(t(lang, "establishment_diets", items=", ".join(diets)))
            if place.review_insight and place.review_insight.generated_at <= today < place.review_insight.expires_at:
                insight = place.review_insight
                lines.append(t(lang, "establishment_reviews", n=insight.sample_size, positive=insight.positive,
                               negative=insight.negative, neutral=insight.neutral, unscored=insight.unscored))
        next_steps = personalize.next_steps(place, lang, self.stop_for_place(place) is not None)
        reply = Reply(lines=lines, speech=lines[:2], places=[self.place_view(place, lang, day)], source_ids=source_ids,
                      maps=maps, followups=[next_steps] if next_steps["options"] else [])
        if place.menu:
            reply.notes.append(t(lang, "menu_note"))
        if place.category == "trail":
            reply.notes.append(t(lang, "trail_note"))
        if place.review_status != "reviewed":
            reply.notes.append(t(lang, "unverified"))
        elif is_stale(place.checked_on, today, self.s.catalog.stale_after_days["place"]):
            reply.notes.append(t(lang, "stale", date=place.checked_on.isoformat()))
        return reply

    def cost(self, place: Place, items: list[str], party: int | None, lang: str, day: date) -> Reply:
        kinds = list(dict.fromkeys(items)) or DEFAULT_ITEMS.get(place.category, [])
        max_age = self.s.catalog.stale_after_days["price"]
        usable = [p for p in place.prices if price_usable(p, day, self.today(), max_age)]
        relevant = [next(p for p in usable if p.kind == k) for k in kinds if any(p.kind == k for p in usable)]
        if not relevant:
            return Reply(kind="unavailable", lines=[t(lang, "cost_none", name=place.name(lang))],
                         places=[self.place_view(place, lang)])
        if party is None and needs_party_size(relevant):
            shared = ", ".join(p.item(lang) for p in relevant if is_shared(p))
            return Reply(kind="clarify", lines=[t(lang, "clarify_party", items=shared)],
                         context=ChatContext(last_place_id=place.id),
                         followups=personalize.followups("cost", {}, lang))
        n = party or 1
        est = estimate(kinds, usable, n)
        lines = [t(lang, "cost_header", low=est.per_person_low, high=est.per_person_high, n=n)]
        cost_lines = []
        for li in est.lines:
            p = li.price
            if li.shared:
                lines.append("• " + t(lang, "cost_line_shared", item=p.item(lang), low=_eur(li.group_low),
                                      high=_eur(li.group_high), n=n))
            else:
                lines.append("• " + t(lang, "cost_line_individual", item=p.item(lang), low=_eur(p.low_eur),
                                      high=_eur(p.high_eur)))
            cost_lines.append(CostLine(item=p.item(lang), low_eur=li.group_low if li.shared else p.low_eur,
                                       high_eur=li.group_high if li.shared else p.high_eur, shared=li.shared))
        missing = [t(lang, "item_" + k) for k in est.missing]
        if missing:
            lines.append(t(lang, "cost_partial", items=", ".join(missing)))
        checked = min(li.price.checked_on for li in est.lines)
        lines.append(t(lang, "cost_checked", date=checked.isoformat()))
        lines.append(t(lang, "cost_vary"))
        view = CostView(party_size=n, per_person_low=est.per_person_low, per_person_high=est.per_person_high,
                        lines=cost_lines, missing=missing, partial=est.partial)
        reply = Reply(lines=lines, speech=[lines[0]], cost=view, places=[self.place_view(place, lang)],
                      source_ids=[li.price.source_id for li in est.lines])
        # Shown as a warning note next to every cost estimate (the UI renders notes highlighted).
        reply.notes.insert(0, t(lang, "cost_accuracy", date=checked.isoformat()))
        reply.followups = personalize.followups("cost", {"party": [str(n)]}, lang)
        return reply


def _eur(v: float) -> str:
    return f"{v:.0f}" if abs(v - round(v)) < 1e-9 else f"{v:.2f}"
