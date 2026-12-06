"""Multiple-choice follow-ups that personalise list answers, and the filters that apply them.

The guide answers straight away and offers these questions as clickable chips. The browser
keeps the guest's choices in ChatContext.prefs and sends them back; only the group and option
ids defined here are accepted, so the browser cannot inject anything else.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date

from .catalog.models import Place
from .i18n import t
from .text import fold

WALK_KM = 2.0
SHORT_DRIVE_KM = 15.0
OUTING_DISTANCE_KM = {"local": 5, "10": 10, "short_drive": SHORT_DRIVE_KM, "20": 20,
                      "longer_drive": 30, "40": 40, "50": 50, "60": 60}
# from–to bands for a day out: stops at least `low` and at most `high` km from the start
OUTING_DISTANCE_RANGES = {"5_15": (5.0, 15.0), "15_30": (15.0, 30.0), "30_60": (30.0, 60.0)}
# "How far are you willing to go?" for place lists: option -> (from km, to km or None for no upper limit).
# "Up to" choices first, then from–to bands. "walk" and "short_drive" keep their ids from older conversations.
DISTANCE_BANDS: dict[str, tuple[float, float | None]] = {
    "1": (0.0, 1.0), "walk": (0.0, WALK_KM), "5": (0.0, 5.0), "10": (0.0, 10.0),
    "short_drive": (0.0, SHORT_DRIVE_KM), "30": (0.0, 30.0),
    "1_5": (1.0, 5.0), "5_15": (5.0, 15.0), "15_30": (15.0, 30.0), "30_plus": (30.0, None),
}
# Beaches "only on foot": distances follow walking paths and every choice is capped at a 30 km
# round trip (15 km each way). The buttons show round-trip distances; ids are the one-way bands above.
WALK_ROUND_TRIP_MAX_KM = 30.0
WALK_DISTANCE_OPTIONS = ("1", "walk", "5", "10", "short_drive", "1_5", "5_15", "any")
# beach facilities that make a beach "organised": umbrellas or sunbeds, a beach bar or canteen
ORGANISED_FACILITIES = frozenset({"umbrellas", "sunbeds", "furniture", "equipped", "full_service",
                                  "beach_club", "resort_beach"})
ORGANISED_FOOD = frozenset({"canteen", "beach_bar"})

# "What type of establishment?": the venue types that suit each topic (catalog establishment classes).
# Only types at least one catalog place of that topic has are offered (see followups).
DESSERT_TYPES = ("pastry_shop", "bakery", "ice_cream")

VENUE_TYPES: dict[str, tuple[str, ...]] = {
    "restaurant": ("traditional_tavern", "seafood_restaurant", "meze_restaurant", "beachfront_restaurant",
                   "pizzeria", "hotel_restaurant", "winery"),
    "dessert": DESSERT_TYPES,
    "cafe": ("beach_cafe", "coffee_shop", "bakery"),
    "bar": ("beach_bar", "cocktail_bar", "beach_club", "wine_bar", "nightclub", "live_music_venue"),
}

# group id -> (multiple choice?, option ids)
GROUPS: dict[str, tuple[bool, tuple[str, ...]]] = {
    "distance": (False, (*DISTANCE_BANDS, "any")),
    "food": (True, ("seafood", "grill", "taverna")),
    "trail_length": (False, ("short", "medium", "long")),
    "trail_start": (False, ("from_here", "any")),
    "interests": (True, ("beach", "food", "bars", "nightlife", "walk", "villages", "sights", "islands", "activities")),
    "outing_hours": (False, ("2", "4", "6", "8", "10")),
    "outing_stops": (False, ("1", "2", "3", "4")),
    "outing_mode": (False, ("driving", "walking")),
    "outing_distance": (False, (*OUTING_DISTANCE_KM, *OUTING_DISTANCE_RANGES, "any", "walk")),
    "outing_first_stop": (False, ("any", "1", "2", "5", "10", "15", "20", "30", "45")),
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
    # three kinds that do not overlap, so every beach is exactly one of them; "with_food" (any beach
    # with food) is still accepted from older conversations but no longer offered
    "beach_vibe": (False, ("organised", "taverna", "quiet", "any", "with_food")),
    "beach_access": (False, ("car", "motorbike", "bicycle", "foot_boat", "boat", "any")),
    "beach_facility": (True, ("full_service", "equipped", "beach_club", "resort_beach", "sunbeds",
                             "umbrellas", "accessibility", "food", "family_friendly")),
    "dietary": (True, ("vegetarian", "vegan", "gluten_free")),
    "cuisine": (True, ("greek", "local_pelion", "seafood", "italian", "mediterranean")),
    "venue_features": (True, tuple(dict.fromkeys(o for opts in VENUE_TYPES.values() for o in opts))),
    "event_when": (False, ("soon", "summer", "any")),
}
# which follow-ups each kind of answer offers, in display order ("dietary" is no longer asked; a diet
# typed in the question, e.g. "vegan restaurants", still filters through the "dietary" group above)
FOR_TOPIC: dict[str, tuple[str, ...]] = {
    "restaurant": ("food", "distance", "order", "cuisine", "venue_features"),
    "cafe": ("distance", "order", "venue_features"),
    "dessert": ("venue_features", "distance", "order"),
    "bar": ("distance", "order", "venue_features"),
    "beach": ("beach_vibe", "beach_access", "distance", "beach_facility"),
    "trail": ("trail_length", "trail_start"),  # "how far" makes no sense for paths: "start from here" covers it
    "activity": ("activity_type", "distance"),
    "outing": ("interests", "outing_hours", "outing_mode", "outing_distance", "outing_first_stop", "outing_stops", "when"),
    "village": ("village_type", "distance"),
    "island": ("island_trip",),
    "attraction": ("distance",),
    "rental": ("rental_kind", "distance"),
    "event": ("event_kind", "event_when"),
    "medical": ("medical_need", "distance"),
    "atm": ("distance",),
    "directions": ("mode",),
    "transit": ("when",),
    "cost": ("party",),
}
DAY_TRIP_KM = 30.0  # islands closer than this (straight line) suit a day trip
# rental option -> catalog rental kinds it covers
RENTAL_KINDS = {"car": ("car",), "scooter": ("scooter", "motorbike"), "bicycle": ("bicycle", "ebike"),
                "boat": ("boat",)}
# outing interest -> catalog category
INTEREST_CATEGORY = {"beach": "beach", "food": "restaurant", "walk": "trail", "villages": "village",
                     "sights": "attraction", "islands": "island", "activities": "activity",
                     "bars": "bar", "nightlife": "bar"}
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


def followups(topic: str, prefs: dict[str, list[str]], lang: str,
              venue_types: set[str] | None = None) -> list[dict]:
    """The follow-up questions for this topic, with the guest's current choices marked.

    `venue_types`: establishment types the catalog has for this topic; "What type of establishment?"
    offers only those (and is left out when fewer than two remain)."""
    groups = []
    for group in FOR_TOPIC.get(topic, ()):
        multi, options = GROUPS[group]
        if group == "venue_features":
            chosen_now = set(prefs.get(group, []))
            options = tuple(o for o in VENUE_TYPES.get(topic, ())
                            if venue_types is None or o in venue_types or o in chosen_now)
            if len(options) < 2:
                continue
        if group == "beach_vibe":
            options = tuple(o for o in options if o != "with_food")
        if group == "outing_distance":
            # Keep accepting "walk" in older conversations without offering it as a driving distance.
            if prefs.get("outing_mode") == ["walking"]:
                continue
            options = (*OUTING_DISTANCE_KM, *OUTING_DISTANCE_RANGES, "any")
        walking = group == "distance" and beach_on_foot(topic, prefs)
        if walking:
            options = WALK_DISTANCE_OPTIONS
        chosen = set(prefs.get(group, []))
        groups.append({"id": group, "question": t(lang, "fu_distance_walk_question" if walking else f"fu_{group}"),
                       "multi": multi,
                       "options": [{"id": o, "label": option_label(lang, group, o, walking), "selected": o in chosen}
                                   for o in options]})
    return groups


# "Getting there?" choice for beaches -> how distances are measured
BEACH_ACCESS_MODE = {"car": "driving", "motorbike": "motorbike", "bicycle": "bicycle", "foot_boat": "walking",
                     "boat": "boat"}


def travel_mode(topic: str, prefs: dict[str, list[str]]) -> str:
    """How the guest travels for this answer: driving unless they chose another way for beaches."""
    if topic != "beach":
        return "driving"
    return BEACH_ACCESS_MODE.get(prefs.get("beach_access", ["any"])[0], "driving")


def beach_on_foot(topic: str, prefs: dict[str, list[str]]) -> bool:
    """The guest asked for beaches reached only on foot: walking distances, capped at a 30 km round trip."""
    return topic == "beach" and prefs.get("beach_access") == ["foot_boat"]


def option_label(lang: str, group: str, option: str, walking: bool = False) -> str:
    if walking and group == "distance":
        if option == "any":
            return t(lang, "fu_distance_walk_any", km=f"{WALK_ROUND_TRIP_MAX_KM:g}")
        low, high = DISTANCE_BANDS[option]
        high = min(high or WALK_ROUND_TRIP_MAX_KM / 2, WALK_ROUND_TRIP_MAX_KM / 2)
        if low:
            return t(lang, "fu_distance_walk_range", low=f"{2 * low:g}", high=f"{2 * high:g}")
        return t(lang, "fu_distance_walk_limit", km=f"{2 * high:g}")
    if group == "beach_facility":
        return t(lang, f"beach_attribute_{option}")
    if group in ("dietary", "cuisine", "venue_features"):
        return t(lang, f"establishment_{option}")
    if group == "outing_hours":
        return t(lang, "outing_hours_choice", hours=option)
    if group == "outing_stops":
        return t(lang, "outing_single_stop" if option == "1" else "outing_stops_choice", count=option)
    if group == "outing_first_stop":
        return t(lang, "fu_outing_first_stop_any" if option == "any" else "fu_outing_first_stop_limit", km=option)
    if group == "outing_distance" and option in OUTING_DISTANCE_KM:
        return t(lang, "fu_outing_distance_limit", km=f"{OUTING_DISTANCE_KM[option]:g}")
    if group == "outing_distance" and option in OUTING_DISTANCE_RANGES:
        low, high = OUTING_DISTANCE_RANGES[option]
        return t(lang, "fu_outing_distance_range", low=f"{low:g}", high=f"{high:g}")
    if group == "distance" and option in DISTANCE_BANDS and option not in ("walk", "short_drive"):
        low, high = DISTANCE_BANDS[option]
        if high is None:
            return t(lang, "fu_distance_over", km=f"{low:g}")
        if low:
            return t(lang, "fu_distance_range", low=f"{low:g}", high=f"{high:g}")
        return t(lang, "fu_distance_limit", km=f"{high:g}")
    if group == "outing_distance" and option == "walk":
        group = "distance"
    if group == "outing_mode":
        group = "mode"
    return t(lang, f"fu_{group}_{option}")


def chosen_labels(topic: str, prefs: dict[str, list[str]], lang: str) -> list[str]:
    walking = beach_on_foot(topic, prefs)
    return [option_label(lang, g, o, walking) for g in FOR_TOPIC.get(topic, ()) for o in prefs.get(g, [])
            if o != "any" and g not in ("mode", "outing_mode", "when", "party", "order")]


_BEACH_TERMS = {
    "full_service": "full service beach|full-service beach|πληρως οργανωμενη παραλια",
    "equipped": "organized beach|organised beach|equipped beach|οργανωμενη παραλια|ausgestatteter strand|plage amenagee|spiaggia attrezzata|strand met voorzieningen|plaza z udogodnieniami|plaja amenajata|оборудван плаж|uredjena plaza|uređena plaža",
    "beach_club": "beach club|strandclub|club de plage|club de playa|club sulla spiaggia|klub plazowy|club de plaja|плажен клуб|klub na plazi",
    "resort_beach": "resort beach|hotel beach|παραλια ξενοδοχειου|hotelstrand|plage d’hotel|plage d'hotel|spiaggia dell’hotel|spiaggia dell'hotel|plaza hotelowa|plaja hotelului|хотелски плаж|hotelska plaza",
    "sunbeds": "sunbed|sun lounger|ξαπλωστρ|sonnenlieg|transat|lettin|ligbed|lezak|sezlong|шезлонг|lezaljk",
    "umbrellas": "with umbrella|with parasol|ομπρελ|sonnenschirm|avec parasol|con ombrellon|met parasol|parasolem|cu umbrele|с чадър|sa suncobran",
    "accessibility": "accessible beach|παραλια με προσβασ|προσβασιμη παραλια|barrierefreier strand|plage accessible|spiaggia accessibile|toegankelijk strand|dostepna plaza|plaja accesibila|достъпен плаж|pristupacna plaza",
    "food": "beach with a restaurant|beach with restaurant|παραλια με εστιατοριο|strand mit restaurant|plage avec restaurant|spiaggia con ristorante|strand met restaurant|plaza z restauracja|plaja cu restaurant|плаж с ресторант|plaza sa restoranom",
    "family_friendly": "family-friendly beach|family friendly beach|beach for families|οικογενειακη παραλια|familienfreundlicher strand|plage familiale|spiaggia per famiglie|gezinsvriendelijk strand|plaza dla rodzin|plaja pentru familii|семеен плаж|plaza za porodice",
}


def beach_terms(message: str) -> list[str]:
    text = fold(message)
    return [key for key, variants in _BEACH_TERMS.items() if any(term in text for term in variants.split("|"))]


_VENUE_TERMS = {
    "traditional_tavern": "traditional tavern|παραδοσιακη ταβερνα|taverne traditionnelle|taverna tradizionale",
    "seafood_restaurant": "seafood restaurant|fish tavern|ψαροταβερνα|fischrestaurant|restaurant de fruits de mer",
    "pizzeria": "pizzeria|πιτσαρια|pizza restaurant|pizzerie|пицария",
    "beach_bar": "beach bar|beachbar|μπιτσ μπαρ|μπιτς μπαρ|beach μπαρ|παραλιακο μπαρ|μπαρ στην παραλια|strandbar|bar de plage|bar sulla spiaggia|bar na plazy|bar pe plaja|плажен бар|bar na plazi",
    "beach_cafe": "beach cafe|beach coffee|καφε στην παραλια|παραλιακο καφε|strandcafe|cafe de plage|caffe in spiaggia|strandcafe|kawiarnia na plazy|cafenea pe plaja|плажно кафене|kafic na plazi",
    "cocktail_bar": "cocktail bar|cocktailbar|cocktails|bar a cocktails|μπαρ κοκτειλ|κοκτειλ|коктейл бар|koktel bar",
    "wine_bar": "wine bar|weinbar|bar a vin|μπαρ κρασιου|vinoteca|винен бар",
    "nightclub": "nightclub|night club|νυχτερινο κλαμπ|discotheque|discoteca|nachtclub|klub nocny|нощен клуб|nocni klub",
    "live_music_venue": "live music venue|ζωντανη μουσικη|livemusik|musique live|musica dal vivo|muzica live",
    "bakery": "bakery|bakeries|αρτοποι|φουρν|backerei|boulangerie|panetteri|bakkerij|piekarni|brutari|пекарн|pekar",
    "pastry_shop": "patisserie|pastry shop|ζαχαροπλαστ|konditorei|pasticceri|banketbakker|cukierni|cofetari|сладкарниц|poslasticarn",
    "ice_cream": "ice cream|ice-cream|gelat|παγωτο|eisdiele|glacier|ijssalon|lodziarni|inghetat|сладолед|sladoled",
    "winery": "winery|wineries|οινοποιειο|weingut|domaine viticole|cantina vinicola|wijnmakerij|winnica|crama|винарна|vinarija",
}
_DIET_TERMS = {
    "vegetarian": "vegetarian|vegetarien|vegetarisch|vegetariano|χορτοφαγ|wegetarian|вегетариан|vegetarij",
    "vegan": "vegan|veganes|veganistisch|wegansk|веган|βιγκαν|veganски",
    "gluten_free": "gluten-free|gluten free|χωρις γλουτενη|glutenfrei|sans gluten|senza glutine|glutenvrij|bezgluten|fara gluten|без глутен|bez glutena",
}


def venue_topic(venues: list[str]) -> str | None:
    """The topic (bar, cafe, restaurant) a typed venue type belongs to: "beach bar" is a bar search."""
    return next((topic for v in venues for topic, types in VENUE_TYPES.items() if v in types), None)


def venue_terms(message: str) -> tuple[list[str], list[str]]:
    text = fold(message)
    return tuple([key for key, variants in group.items() if any(term in text for term in variants.split("|"))]
                 for group in (_VENUE_TERMS, _DIET_TERMS))


def _text(p: Place) -> str:
    sections = " ".join(m.section for m in p.menu)
    return " ".join(x for x in (p.name_en, p.name_el, p.description_en or "", p.description_el or "", sections)
                    if x).lower()


def _has(p: Place, key: str) -> bool:
    return any(k in _text(p) for k in _KEYWORDS[key])


def no_road(p: Place) -> bool:
    """True for places no road reaches (hidden coves): their road distance would mislead."""
    return _has(p, "no_road")


def outing_distance_band(option: str) -> tuple[float, float | None]:
    """(from km, to km) for the outing distance choice; (0, None) for any distance."""
    if option in OUTING_DISTANCE_RANGES:
        return OUTING_DISTANCE_RANGES[option]
    return 0.0, OUTING_DISTANCE_KM.get(option)


def is_organised(p: Place, facilities: set[str]) -> bool:
    """An organised beach: umbrellas or sunbeds (facility evidence), or a beach bar or canteen."""
    return bool(facilities & ORGANISED_FACILITIES or ORGANISED_FOOD & set(p.food_nearby))


def matches(p: Place, topic: str, prefs: dict[str, list[str]], km_from_guest: Callable[[Place], float],
            organised: Callable[[Place], bool] | None = None) -> bool:
    """True when the place fits every choice the guest made for this topic.

    `organised` tells whether a beach has umbrellas, sunbeds, a beach bar or a canteen (it needs the
    dated facility evidence, which the guide holds)."""
    groups = FOR_TOPIC.get(topic, ())
    distance = prefs.get("distance", ["any"])[0] if "distance" in groups else "any"
    band = DISTANCE_BANDS.get(distance)
    if beach_on_foot(topic, prefs):  # walking: never more than a 30 km round trip, whatever was chosen
        low, high = band or (0.0, None)
        band = (low, min(high or WALK_ROUND_TRIP_MAX_KM / 2, WALK_ROUND_TRIP_MAX_KM / 2))
    if band is not None and p.category != "island":
        km = km_from_guest(p)
        low, high = band
        if km < low or (high is not None and km > high):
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
    vibe = prefs.get("beach_vibe", ["any"])[0] if "beach_vibe" in groups else "any"
    if vibe != "any":
        org = is_organised(p, set()) if organised is None else organised(p)
        if (vibe == "with_food" and not p.has_food) or (vibe == "organised" and not org) or (
                vibe == "taverna" and (org or not p.has_food)) or (vibe == "quiet" and (p.has_food or org)):
            return False
    if "beach_access" in groups and prefs.get("beach_access", ["any"])[0] != "any":
        choice = prefs["beach_access"][0]
        if choice in ("car", "motorbike", "bicycle") and _has(p, "no_road"):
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


def description_choices(places: list[Place], lang: str, day: date | None = None) -> dict:
    return {"id": "descriptions", "question": t(lang, "fu_descriptions"), "multi": False,
            "options": [{"id": p.id, "label": p.name(lang), "browse": {"place_id": p.id, "visit_date": day}}
                        for p in places]}


def has_distance_limit(topic: str, prefs: dict[str, list[str]]) -> bool:
    if topic == "outing":
        return "outing_distance" in prefs and prefs["outing_distance"] != ["any"]
    groups = FOR_TOPIC.get(topic, ())
    return any(g in groups and prefs.get(g, ["any"]) != ["any"] for g in ("distance", "trail_start"))


def without_distance_limit(prefs: dict[str, list[str]]) -> dict[str, list[str]]:
    return {group: values for group, values in prefs.items() if group not in ("distance", "trail_start", "outing_distance")}


def browse_choices(lang: str, can_expand: bool, wide: bool, previous_offset: int | None = None,
                   next_offset: int = 0, total: int = 0) -> dict:
    options = []
    if can_expand:
        options.append({"id": "expand_distance", "label": t(lang, "fu_expand_distance"),
                        "browse": {"wide": True}})
    if previous_offset is not None:
        options.append({"id": "previous_results", "label": t(lang, "fu_previous_results"),
                        "browse": {"wide": wide, "offset": previous_offset}})
    if next_offset < total:
        options.append({"id": "more_results", "label": t(lang, "fu_more_results"),
                        "browse": {"wide": wide, "offset": next_offset}})
    return {"id": "browse", "question": t(lang, "fu_browse"), "multi": False, "options": options}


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
    ("beach", "🏖"), ("restaurant", "🍽"), ("cafe", "☕"), ("dessert", "🍦"), ("bar", "🍸"), ("village", "🏘"), ("trail", "🥾"),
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
    """The start screen: one tile per topic, with the questions asked before answering."""
    out = []
    for topic, icon in START_TOPICS:
        if topic == "transit":
            questions = [_dest_group("transit_dest", lang, TRANSIT_DESTS)] + followups("transit", {}, lang)
        elif topic == "airport":
            mode = followups("directions", {}, lang)[0]
            mode["options"] = [o for o in mode["options"] if o["id"] != "walking"]
            questions = [_dest_group("airport_dest", lang, AIRPORT_DESTS), mode]
        elif topic == "outing":
            questions = followups(topic, {}, lang)
        else:
            questions = followups(topic, {}, lang)[:3]
        out.append({"id": topic, "icon": icon, "label": t(lang, f"start_{topic}"),
                    "message": t(lang, f"start_{topic}_send"), "questions": questions})
    return out
