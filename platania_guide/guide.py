"""Request pipeline: extract -> validate scope -> resolve places -> handler -> localized reply.

The model only proposes fields. This module decides what is allowed, resolves
names to catalog IDs, enforces the radius on every destination, and renders
every visitor-facing sentence from i18n templates.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from datetime import date

from .catalog.models import Place
from .catalog.repository import Catalog
from .config import Settings
from .costs import DEFAULT_ITEMS, estimate, is_shared, needs_party_size
from .freshness import hours_on, is_stale, price_usable
from .geo import geodesic_distance_m, within_radius
from .i18n import TEMPLATES, fmt_km, t
from .llm import ExtractionError, IntentExtractor
from .routing import Router, RouteUnavailable
from .schemas import (ChatContext, ChatRequest, ChatResponse, CostLine, CostView, ExtractedRequest, RouteView,
                      SourceRef)
from .text import contains_greek

log = logging.getLogger(__name__)

MAX_LIST = 6
NEEDS_PLACE = ("directions", "visit_details", "visit_cost")
HAS_HOURS = ("restaurant", "cafe", "bar", "attraction")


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
    context: ChatContext = field(default_factory=ChatContext)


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

    # -- helpers -----------------------------------------------------------
    def straight_km(self, place: Place) -> float:
        return geodesic_distance_m(self.center[0], self.center[1], place.lat, place.lon) / 1000.0

    def eligible(self, place: Place) -> bool:
        if place.category == "campsite":
            return False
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

    def place_view(self, p: Place, lang: str) -> dict:
        return {"id": p.id, "name": p.name(lang), "name_el": p.name_el, "category": p.category,
                "lat": p.lat, "lon": p.lon, "straight_line_km": round(self.straight_km(p), 1),
                "reviewed": p.review_status == "reviewed"}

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
        today = self.today()
        message = req.message.strip()
        if len(message) > self.s.server.max_message_chars:
            message = message[: self.s.server.max_message_chars]
        try:
            ex = self.extractor.extract(message, today)
        except ExtractionError:
            lang = req.language if req.language in self.s.languages.released else (
                "el" if contains_greek(message) else self.s.languages.default)
            return ChatResponse(language=lang, kind="error", text=t(lang, "error_parse"),
                                speech=t(lang, "error_parse"), context=req.context)
        lang, notes = self.resolve_language(req, ex)
        try:
            reply = self.dispatch(req, ex, lang, message)
        except Exception:  # noqa: BLE001 - visitor gets a localized fallback, details go to the log
            log.exception("handler failed")
            reply = Reply(kind="error", lines=[t(lang, "error_dependency")])
        if ex.has_unrelated_part and reply.kind not in ("refusal", "error"):
            reply.lines.append(t(lang, "mixed_decline"))
            reply.speech.append(t(lang, "mixed_decline"))
        # Log the shape of the request only: no message text, no coordinates.
        log.info("chat intent=%s kind=%s lang=%s voice=%s ms=%.0f", ex.intent, reply.kind, lang, req.via_voice,
                 (time.perf_counter() - started) * 1000)
        return ChatResponse(
            language=lang, kind=reply.kind, text="\n".join(reply.lines),
            speech=" ".join(reply.speech or reply.lines[:1]), places=reply.places, route=reply.route,
            cost=reply.cost, sources=self.sources(reply.source_ids), context=reply.context,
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
        party = ex.party_size or ctx.party_size

        if intent == "unrelated":
            return Reply(kind="refusal", lines=[t(lang, "refusal", radius=self.radius())])
        if intent == "greeting":
            return Reply(lines=[t(lang, "greeting", guide=self.s.guide.name.get(lang, self.s.guide.name["en"]),
                                  radius=self.radius())])

        origin, origin_reply = self.resolve_origin(req, ex, lang)
        if origin_reply:
            return origin_reply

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
        new_ctx = ChatContext(last_place_id=place.id if place else ctx.last_place_id, party_size=party)

        if intent == "recommend" and ex.category:
            reply = self.recommend(ex.category, lang, origin, day)
        elif intent == "outing":
            reply = self.outing(lang, origin, day)
        elif intent == "directions":
            if place is None:
                reply = Reply(kind="clarify", lines=[t(lang, "clarify_destination")])
            else:
                reply = self.directions(place, ex.mode, lang, origin, day)
        elif intent == "visit_cost":
            if place is None:
                reply = Reply(kind="clarify", lines=[t(lang, "clarify_destination")])
            else:
                reply = self.cost(place, ex.cost_items, party, lang, day)
        elif place is not None:
            reply = self.details(place, lang, day)
        elif ex.category:
            reply = self.recommend(ex.category, lang, origin, day)
        else:
            reply = Reply(kind="clarify", lines=[t(lang, "clarify_generic")])
        if not origin.verified and reply.route is not None:
            reply.notes.append(t(lang, "origin_unverified"))
        reply.context = new_ctx
        return reply

    # -- resolution --------------------------------------------------------
    def resolve_origin(self, req: ChatRequest, ex: ExtractedRequest, lang: str) -> tuple[Origin, Reply | None]:
        if req.origin_id and req.origin_id != self.s.origin.default.id:
            p = self.catalog.get(req.origin_id)
            if p is not None:
                return self.origin_from_place(p, lang), None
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
        # Filter by scope and confirmed restrictions before ranking.
        candidates = [p for p in self.catalog.by_category(category)
                      if self.eligible(p) and not self.closures(p, day)]
        return sorted(candidates, key=lambda p: geodesic_distance_m(origin.lat, origin.lon, p.lat, p.lon))

    def recommend(self, category: str, lang: str, origin: Origin, day: date) -> Reply:
        places = self.ranked(category, origin, day)[:MAX_LIST]
        if not places:
            return Reply(lines=[t(lang, "recommend_none", category=t(lang, "cats_" + category).lower())])
        lines = [t(lang, "recommend_intro", category=t(lang, "cats_" + category), radius=self.radius())]
        for p in places:
            line = "• " + t(lang, "place_line", name=p.name(lang), name_alt=self.alt_name(p, lang),
                            km=fmt_km(self.straight_km(p), lang))
            hs = hours_on(p.hours, day, self.today(), self.s.catalog.stale_after_days["hours"])
            if hs.state == "closed":
                line += " — " + t(lang, "hours_closed", date=day.isoformat())
            lines.append(line)
        reply = Reply(lines=lines, speech=[lines[0] + " " + ", ".join(p.name(lang) for p in places[:3]) + "."],
                      places=[self.place_view(p, lang) for p in places],
                      source_ids=[p.source_id for p in places if p.source_id])
        if any(p.review_status != "reviewed" for p in places):
            reply.notes.append(t(lang, "unverified"))
        return reply

    def outing(self, lang: str, origin: Origin, day: date) -> Reply:
        lines, places = [], []
        for cat in ("beach", "attraction", "restaurant", "cafe"):
            ranked = self.ranked(cat, origin, day)
            if ranked:
                p = ranked[0]
                places.append(p)
                lines.append(f"• {t(lang, 'cat_' + cat).capitalize()}: {p.name(lang)} "
                             f"({fmt_km(self.straight_km(p), lang)} km)")
        if not lines:
            return Reply(kind="clarify", lines=[t(lang, "clarify_generic")])
        return Reply(lines=lines, places=[self.place_view(p, lang) for p in places],
                     source_ids=[p.source_id for p in places if p.source_id])

    def directions(self, place: Place, mode: str | None, lang: str, origin: Origin, day: date) -> Reply:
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
        try:
            r = self.router.route((origin.lat, origin.lon), dest, mode, locale)
        except RouteUnavailable as exc:
            log.warning("route unavailable: %s", exc)
            return Reply(kind="unavailable", lines=[
                t(lang, "route_unavailable", mode=mode_lc, name=place.name(lang), lat=f"{dest[0]:.5f}",
                  lon=f"{dest[1]:.5f}", name_el=place.name_el),
                t(lang, "route_straight", radius=self.radius(), km=straight),
            ], places=[self.place_view(place, lang)])
        header = t(lang, "route_header", mode=t(lang, f"mode_{mode}"), origin=origin.name, destination=place.name(lang),
                   km=fmt_km(r.distance_km, lang), minutes=round(r.duration_min))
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
                     source_ids=[place.source_id] if place.source_id else [])

    def details(self, place: Place, lang: str, day: date) -> Reply:
        lines = [t(lang, "details_header", name=place.name(lang), name_alt=self.alt_name(place, lang),
                   category=t(lang, "cat_" + place.category), km=fmt_km(self.straight_km(place), lang))]
        desc = place.description(lang)
        if desc:
            lines.append(desc)
        source_ids = [place.source_id] if place.source_id else []
        today = self.today()
        hs = hours_on(place.hours, day, today, self.s.catalog.stale_after_days["hours"])
        if hs.state == "open":
            lines.append(t(lang, "hours_open", date=day.isoformat(), opens=hs.opens, closes=hs.closes))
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
        reply = Reply(lines=lines, speech=lines[:2], places=[self.place_view(place, lang)], source_ids=source_ids)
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
                         context=ChatContext(last_place_id=place.id))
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
        return Reply(lines=lines, speech=[lines[0]], cost=view, places=[self.place_view(place, lang)],
                     source_ids=[li.price.source_id for li in est.lines])


def _eur(v: float) -> str:
    return f"{v:.0f}" if abs(v - round(v)) < 1e-9 else f"{v:.2f}"
