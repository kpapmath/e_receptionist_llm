"""Multiple-choice follow-ups that personalise list answers, and the filters that apply them.

The guide answers straight away and offers these questions as clickable chips. The browser
keeps the guest's choices in ChatContext.prefs and sends them back; only the group and option
ids defined here are accepted, so the browser cannot inject anything else.
"""

from __future__ import annotations

from collections.abc import Callable

from .catalog.models import Place
from .i18n import t

# group id -> (multiple choice?, option ids)
GROUPS: dict[str, tuple[bool, tuple[str, ...]]] = {
    "distance": (False, ("walk", "short_drive", "any")),
    "food": (True, ("seafood", "grill", "taverna")),
    "trail_length": (False, ("short", "medium", "long")),
    "trail_start": (False, ("from_here", "any")),
    "interests": (True, ("beach", "food", "walk", "villages", "islands", "activities")),
    "activity_type": (True, ("water", "riding", "adventure")),
    "village_type": (False, ("seaside", "mountain", "any")),
    "island_trip": (False, ("day_trip", "overnight", "any")),
    "rental_kind": (True, ("car", "scooter", "bicycle", "boat")),
    "event_kind": (True, ("festival", "sport", "culture")),
    "medical_need": (False, ("emergency", "doctor", "pharmacy")),
    "mode": (False, ("driving", "walking", "public_transport")),
    "when": (False, ("today", "tomorrow", "saturday", "sunday")),
    "party": (False, ("1", "2", "4", "6")),
    "order": (False, ("rating", "distance")),
    "beach_vibe": (False, ("with_food", "quiet", "any")),
    "beach_access": (False, ("car", "foot_boat", "any")),
    "event_when": (False, ("soon", "summer", "any")),
}
# which follow-ups each kind of answer offers, in display order
FOR_TOPIC: dict[str, tuple[str, ...]] = {
    "restaurant": ("food", "distance", "order"),
    "cafe": ("distance", "order"),
    "bar": ("distance", "order"),
    "beach": ("beach_vibe", "beach_access", "distance"),
    "trail": ("trail_length", "trail_start"),
    "activity": ("activity_type", "distance"),
    "outing": ("interests", "distance"),
    "village": ("village_type", "distance"),
    "island": ("island_trip",),
    "attraction": ("distance",),
    "rental": ("rental_kind", "distance"),
    "event": ("event_kind", "event_when"),
    "medical": ("medical_need",),
    "atm": ("distance",),
    "directions": ("mode",),
    "transit": ("when",),
    "cost": ("party",),
}
DAY_TRIP_KM = 30.0  # islands closer than this (straight line) suit a day trip
# rental option -> catalog rental kinds it covers
RENTAL_KINDS = {"car": ("car",), "scooter": ("scooter", "motorbike"), "bicycle": ("bicycle", "ebike"),
                "boat": ("boat",)}
WALK_KM = 2.0
SHORT_DRIVE_KM = 15.0
# outing interest -> catalog category
INTEREST_CATEGORY = {"beach": "beach", "food": "restaurant", "walk": "trail", "villages": "village",
                     "islands": "island", "activities": "activity"}
_KEYWORDS = {
    "seafood": ("fish", "seafood", "ψαρ", "θαλασσιν"),
    "grill": ("grill", "meat", "ψησταρ", "κρέα"),
    "taverna": ("taverna", "tavern", "ταβέρν"),
    "water": ("kayak", "div", "sail", "boat", "snorkel", "καγιάκ", "κατάδυσ"),
    "riding": ("horse", "riding", "bike", "cycl", "ιππασ", "ποδήλ"),
    "adventure": ("adventure", "rafting", "zip", "extreme", "περιπέτ"),
    "no_road": ("no road reaches", "δεν φτάνει δρόμος"),
    "short_walk": ("short walk from the nearest road", "λίγα λεπτά με τα πόδια"),
    "seaside": ("seaside", "coast", "harbour", "fishing", "beach", "παραθαλάσσ", "λιμάν", "ψαροχώρ"),
    "mountain": ("mountain", "hill", "ορειν", "λόφ"),
    "emergency": ("hospital", "emergency", "νοσοκομ", "επειγ"),
    "doctor": ("health centre", "doctor", "clinic", "κέντρο υγείας", "γιατρ"),
    "pharmacy": ("pharmac", "φαρμακ"),
}
# Next-step chips: clicking one sends this question (per language) as the guest's next message.
TOPIC_ACTIONS = ("beach", "restaurant", "trail", "outing", "transit", "event")


def clean(prefs: dict | None) -> dict[str, list[str]]:
    """Keep only known groups and options; single-choice groups keep one option."""
    out: dict[str, list[str]] = {}
    for group, values in (prefs or {}).items():
        if group not in GROUPS or not isinstance(values, list):
            continue
        multi, options = GROUPS[group]
        chosen = [v for v in dict.fromkeys(values) if isinstance(v, str) and v in options]
        if chosen:
            out[group] = chosen if multi else chosen[-1:]
    return out


def followups(topic: str, prefs: dict[str, list[str]], lang: str) -> list[dict]:
    """The follow-up questions for this topic, with the guest's current choices marked."""
    groups = []
    for group in FOR_TOPIC.get(topic, ()):
        multi, options = GROUPS[group]
        chosen = set(prefs.get(group, []))
        groups.append({"id": group, "question": t(lang, f"fu_{group}"), "multi": multi,
                       "options": [{"id": o, "label": t(lang, f"fu_{group}_{o}"), "selected": o in chosen}
                                   for o in options]})
    return groups


def chosen_labels(topic: str, prefs: dict[str, list[str]], lang: str) -> list[str]:
    return [t(lang, f"fu_{g}_{o}") for g in FOR_TOPIC.get(topic, ()) for o in prefs.get(g, [])
            if o != "any" and g not in ("mode", "when", "party", "order")]


def _text(p: Place) -> str:
    sections = " ".join(m.section for m in p.menu)
    return " ".join(x for x in (p.name_en, p.name_el, p.description_en or "", p.description_el or "", sections)
                    if x).lower()


def _has(p: Place, key: str) -> bool:
    return any(k in _text(p) for k in _KEYWORDS[key])


def has_food(p: Place) -> bool:
    """A beach "with taverna": a restaurant, canteen or beach bar within 1 km (see catalog/food.py),
    or a description that says it has tavernas."""
    return p.has_food or _has(p, "taverna")


def no_road(p: Place) -> bool:
    """True for places no road reaches (hidden coves): their road distance would mislead."""
    return _has(p, "no_road")


def matches(p: Place, topic: str, prefs: dict[str, list[str]], km_from_guest: Callable[[Place], float]) -> bool:
    """True when the place fits every choice the guest made for this topic."""
    groups = FOR_TOPIC.get(topic, ())
    distance = prefs.get("distance", ["any"])[0] if "distance" in groups else "any"
    if distance != "any" and p.category != "island":
        km = km_from_guest(p)
        if km > (WALK_KM if distance == "walk" else SHORT_DRIVE_KM):
            return False
    for key in ("food", "activity_type"):
        if key in groups and prefs.get(key) and not any(_has(p, k) for k in prefs[key]):
            return False
    if "trail_length" in groups and prefs.get("trail_length") and p.trail_km:
        band = prefs["trail_length"][0]
        if (band == "short" and p.trail_km >= 5) or (band == "medium" and not 5 <= p.trail_km <= 9) or (
                band == "long" and p.trail_km <= 9):
            return False
    if "trail_start" in groups and prefs.get("trail_start") == ["from_here"] and km_from_guest(p) > WALK_KM:
        return False
    if "beach_vibe" in groups and prefs.get("beach_vibe", ["any"])[0] != "any":
        if has_food(p) != (prefs["beach_vibe"][0] == "with_food"):
            return False
    if "beach_access" in groups and prefs.get("beach_access", ["any"])[0] != "any":
        choice = prefs["beach_access"][0]
        if choice == "car" and _has(p, "no_road"):
            return False
        if choice == "foot_boat" and not (_has(p, "no_road") or _has(p, "short_walk")):
            return False
    for key in ("village_type", "medical_need"):
        choice = prefs.get(key, ["any"])[0] if key in groups else "any"
        if choice != "any" and not _has(p, choice):
            return False
    if "island_trip" in groups and prefs.get("island_trip", ["any"])[0] != "any":
        near = km_from_guest(p) <= DAY_TRIP_KM
        if near != (prefs["island_trip"][0] == "day_trip"):
            return False
    if "rental_kind" in groups and prefs.get("rental_kind"):
        wanted = {k for o in prefs["rental_kind"] for k in RENTAL_KINDS[o]}
        if not wanted & set(p.rental_kinds):
            return False
    return True


def action_group(group_id: str, lang: str, options: list[tuple[str, str]]) -> dict:
    """A group of next-step chips; each option sends its question as the guest's next message."""
    return {"id": group_id, "question": t(lang, f"fu_{group_id}"), "multi": False,
            "options": [{"id": oid, "label": label, "selected": False, "send": send}
                        for oid, (label, send) in ((o[0], o[1]) for o in options)]}


def topics(lang: str) -> dict:
    return action_group("topics", lang, [(k, (t(lang, f"fu_topics_{k}"), t(lang, f"fu_topics_{k}_send")))
                                         for k in TOPIC_ACTIONS])


def next_steps(place: Place, lang: str, has_transit: bool) -> dict:
    name = place.name(lang)
    opts = []
    if place.category != "island":
        opts += [("drive", (t(lang, "fu_next_drive"), t(lang, "fu_next_drive_send", name=name))),
                 ("walk", (t(lang, "fu_next_walk"), t(lang, "fu_next_walk_send", name=name)))]
    if has_transit or place.category == "island":
        opts.append(("transit", (t(lang, "fu_next_transit"), t(lang, "fu_next_transit_send", name=name))))
    return action_group("next", lang, [(o[0], o[1]) for o in opts])


def active(topic: str, prefs: dict[str, list[str]]) -> bool:
    return bool(chosen_labels(topic, prefs, "en"))


# -- start screen ------------------------------------------------------------------
# Topic tiles: icon, the question sent when the guest finishes, and the questions asked first.
# A "dest" question's options carry their own message (where to go), replacing the topic's.
START_TOPICS: tuple[tuple[str, str], ...] = (
    ("beach", "🏖"), ("restaurant", "🍽"), ("cafe", "☕"), ("bar", "🍸"), ("village", "🏘"), ("trail", "🥾"),
    ("island", "⛴"), ("activity", "🚣"), ("rental", "🚗"), ("event", "🎉"), ("transit", "🚌"), ("airport", "✈"),
    ("outing", "🗺"), ("medical", "⚕"), ("atm", "🏧"),
)
TRANSIT_DESTS = ("volos", "skiathos", "skopelos", "alonissos", "volos_airport")
AIRPORT_DESTS = ("volos", "thessaloniki", "athens")


def _dest_group(group_id: str, lang: str, options: tuple[str, ...]) -> dict:
    return {"id": group_id, "question": t(lang, f"start_{group_id}"), "multi": False,
            "options": [{"id": o, "label": t(lang, f"start_{group_id}_{o}"), "selected": False,
                         "message": t(lang, f"start_{group_id}_{o}_send")} for o in options]}


def start_topics(lang: str) -> list[dict]:
    """The start screen: one tile per topic, each with up to three questions asked before answering."""
    out = []
    for topic, icon in START_TOPICS:
        if topic == "transit":
            questions = [_dest_group("transit_dest", lang, TRANSIT_DESTS)] + followups("transit", {}, lang)
        elif topic == "airport":
            mode = followups("directions", {}, lang)[0]
            mode["options"] = [o for o in mode["options"] if o["id"] != "walking"]
            questions = [_dest_group("airport_dest", lang, AIRPORT_DESTS), mode]
        else:
            questions = followups(topic, {}, lang)
        out.append({"id": topic, "icon": icon, "label": t(lang, f"start_{topic}"),
                    "message": t(lang, f"start_{topic}_send"), "questions": questions[:3]})
    return out
