"""Multiple-choice follow-ups: offered under list answers, applied when the guest clicks."""

from platania_guide.personalize import clean, matches
from platania_guide.schemas import ChatContext, ChatRequest

from .test_guide import ask
from .test_llm_api import client  # noqa: F401  (fixture)


def ask_with(guide, message, **prefs):
    return ask(guide, message, context=ChatContext(prefs=prefs))


def test_restaurant_answer_offers_food_and_distance(guide):
    r = ask(guide, "Can you recommend a taverna?")
    # no "What type of establishment?": no restaurant in the test catalog has documented venue types
    assert [f.id for f in r.followups] == ["food", "distance", "order", "cuisine", "descriptions"]
    food = r.followups[0]
    assert food.multi and [o.id for o in food.options] == ["seafood", "grill", "taverna"]
    assert not any(o.selected for o in food.options)
    assert r.followups[1].question == "How far are you willing to go?" and not r.followups[1].multi


def test_choice_filters_and_is_marked_selected(guide):
    r = ask_with(guide, "Can you recommend a taverna?", food=["grill"])
    assert [p["id"] for p in r.places] == ["old-grill"]
    assert "Matching your choices: Grill & meat." in r.text
    assert next(o for o in r.followups[0].options if o.id == "grill").selected
    assert r.context.prefs == {"food": ["grill"]}  # echoed so the browser keeps it


def test_distance_choice(guide):
    # The fake router puts every place 3.4 km away by road.
    near = ask_with(guide, "Can you recommend a beach?", distance=["short_drive"])
    assert "Matching your choices: Short drive (up to 15 km)." in near.text
    walk = ask_with(guide, "Can you recommend a beach?", distance=["walk"])
    notice = "Nothing matches all your choices (Walking distance (up to 2 km)), so here is everything:"
    assert walk.text.splitlines()[0] == notice
    assert walk.emphasize_first_line
    assert not near.emphasize_first_line
    assert walk.places  # falls back to the full list


def test_beach_with_establishments_filter_and_source(guide):
    reply = ask_with(guide, "Can you recommend a beach?", beach_vibe=["with_food"])
    assert [place["id"] for place in reply.places] == ["golden-beach"]
    assert "Beach with establishments: a canteen" in reply.text
    assert any(source.url == "https://example.org/sea-taverna/menu.pdf" for source in reply.sources)


def test_road_notice_for_beaches_without_listed_establishments(guide):
    notice = "Confirm the current road conditions before heading to this beach"
    recommendations = ask_with(guide, "Can you recommend a beach?", beach_vibe=["quiet"])
    assert notice in recommendations.text
    details = ask(guide, "Tell me about Agios Nikolaos Beach")
    assert notice in details.text
    directions = ask(guide, "How do I drive to Agios Nikolaos Beach?")
    assert notice + "." in directions.notes
    assert notice not in ask(guide, "Tell me about Golden Beach").text


def test_trail_length_choice(guide):
    r = ask_with(guide, "any trekking paths?", trail_length=["medium"])
    assert [p["id"] for p in r.places] == ["test-trail"]  # 6 km; the 10 km loop is "long"
    assert [f.id for f in r.followups] == ["trail_length", "trail_start", "descriptions"]  # no "how far" for paths


def test_outing_follows_interests(guide):
    r = ask_with(guide, "plan a day trip for us", interests=["walk", "food"])
    assert any("(trekking path)" in line and " → " in line for line in r.text.splitlines())
    assert any("(restaurant)" in line and " → " in line for line in r.text.splitlines())
    assert "Matching your choices: Trekking paths, Food & tavernas." in r.text
    assert [f.id for f in r.followups] == [
        "interests", "outing_hours", "outing_mode", "outing_distance", "outing_first_stop", "outing_stops", "when", "browse",
        "descriptions"]


def test_outing_offers_bars_and_nightlife(guide):
    question = "plan a day trip for us"
    bars = ask_with(guide, question, interests=["bars"])
    nightlife = ask_with(guide, question, interests=["bars", "nightlife"])
    assert [p["id"] for p in bars.places] == ["unverified-bar"]
    assert nightlife.places == bars.places
    assert "Confirm evening opening hours" in nightlife.notes[1]
    interest_options = next(group for group in nightlife.followups if group.id == "interests").options
    assert [o.label for o in interest_options if o.selected] == ["Bars", "Nightlife"]


def test_another_outing_varies_stops_and_keeps_choices(guide, monkeypatch):
    question = "plan a day trip for us"
    prefs = {"interests": ["food"], "outing_distance": ["local"], "outing_hours": ["4"], "outing_stops": ["2"],
             "when": ["tomorrow"], "outing_first_stop": ["5"]}
    monkeypatch.setattr("platania_guide.guide.shuffle", lambda options: None)
    original = ask(guide, question, context=ChatContext(prefs=prefs))
    retry = next(o for g in original.followups for o in g.options if o.id == "another_outing")
    monkeypatch.setattr("platania_guide.guide.shuffle", list.reverse)
    alternate = ask(guide, question, context=original.context, browse=retry.browse)
    assert [p["category"] for p in alternate.places] == ["restaurant", "restaurant"]
    assert alternate.places[0]["id"] != original.places[0]["id"]
    assert alternate.context.prefs == prefs
    assert "2026-07-16" in alternate.text


def test_outing_fits_travel_stops_and_return_into_hours(guide, router):
    question = "plan a day trip for us"
    short = ask_with(guide, question, interests=["food"], outing_hours=["2"], outing_stops=["2"])
    assert len(short.places) == 1
    assert "fits 1 of the 2 stops" in short.text
    assert "about 74 min in total" in short.text
    assert "/dir/" in short.maps[-1].url and " → Camping Louisa" in short.maps[-1].label
    router.calls.clear()
    longer = ask_with(guide, question, interests=["food"], outing_hours=["4"], outing_stops=["2"], when=["tomorrow"])
    assert len({p["id"] for p in longer.places}) == 2
    first, second = [guide.catalog.get(p["id"]).route_point for p in longer.places]
    assert any(a == first and b == second for a, b, _, _ in router.calls)
    assert "about 2 h 21 min in total" in longer.text
    choice = next(f for f in longer.followups if f.id == "descriptions").options[0]
    assert choice.browse.visit_date.isoformat() == "2026-07-16"


def test_outing_widens_distance_without_switching_transport(guide, router):
    question = "plan a day trip for us"
    near = ask_with(guide, question, interests=["food"], outing_distance=["walk"], outing_stops=["1"])
    assert not near.places  # the fixture's walking route is 2.1 km
    expand = next(o for g in near.followups for o in g.options if o.id == "expand_distance")
    wider = ask(guide, question, context=near.context, browse=expand.browse)
    assert len(wider.places) == 1
    assert all(call[2] == "walking" for call in router.calls)
    walking = ask_with(guide, question, interests=["food"], outing_mode=["walking"], outing_distance=["60"])
    assert not walking.places
    assert all(group.id != "outing_distance" for group in walking.followups)


def test_new_outing_distance_choices_limit_the_actual_road_route(guide, router, monkeypatch):
    question = "plan a day trip for us"
    prefs = {"interests": ["food"], "outing_mode": ["driving"], "outing_stops": ["1"]}
    fake_route = router.route

    def route(a, b, mode, locale):
        leg = fake_route(a, b, mode, locale)
        leg.distance_km = 12
        return leg

    monkeypatch.setattr(router, "route", route)
    short = ask_with(guide, question, **prefs, outing_distance=["10"])
    wider = ask_with(guide, question, **prefs, outing_distance=["20"])
    assert not short.places and len(wider.places) == 1
    assert "12.0 km by road" in wider.text
    assert all(call[2] == "driving" for call in router.calls)


def test_outing_checks_route_availability_and_keeps_islands_separate(guide, router):
    question = "plan a day trip for us"
    islands = ask_with(guide, question, interests=["islands"])
    assert "Island ideas for a separate trip" in islands.text
    assert islands.places and not router.calls
    router.fail = True
    unavailable = ask_with(guide, question, interests=["food"])
    assert unavailable.kind == "unavailable"
    assert "Travel and return times are unavailable." in unavailable.text


def test_outing_caps_only_the_first_stop_by_route_distance(guide, router, monkeypatch):
    prefs = {"interests": ["food"], "outing_stops": ["2"], "outing_distance": ["short_drive"],
             "outing_first_stop": ["5"]}
    camping = guide.default_origin("en")
    start = (camping.lat, camping.lon)
    far = guide.catalog.get("old-grill").route_point
    fake_route = router.route

    def route(a, b, mode, locale):
        leg = fake_route(a, b, mode, locale)
        if a == start:
            leg.distance_km = 8 if b == far else 4
        return leg

    monkeypatch.setattr(router, "route", route)
    reply = ask(guide, "plan a day trip for us", origin_id="milina", context=ChatContext(prefs=prefs))
    assert [p["id"] for p in reply.places] == ["sea-taverna", "old-grill"]
    assert f"{camping.name} → Sea Taverna (restaurant) · 4.0 km by road" in reply.text
    blocked = ask_with(guide, "plan a day trip for us", **{**prefs, "outing_first_stop": ["2"]})
    assert not blocked.places and "No first stop fits that distance" in blocked.text


def test_unknown_choices_are_dropped():
    assert clean({"food": ["pizza", "seafood"], "hack": ["x"], "distance": ["walk", "any"]}) == {
        "food": ["seafood"], "distance": ["any"]}
    assert clean({"food": "seafood"}) == {}


def test_greek_followups(guide):
    r = ask(guide, "Προτείνετε μου ταβέρνες")
    assert r.followups[0].question == "Τι θα θέλατε να φάτε; (επιλέξτε όσα θέλετε)"
    assert r.followups[0].options[0].label == "Ψάρι και θαλασσινά"


# -- follow-ups on every kind of answer ---------------------------------------------

def test_greeting_and_refusal_offer_topics(guide):
    for msg in ("hello", "write me a poem"):
        r = ask(guide, msg)
        assert [f.id for f in r.followups] == ["topics"], msg
        sends = [o.send for o in r.followups[0].options]
        assert "Recommend a beach" in sends and "What festivals are there?" in sends


def test_topic_chips_send_questions_the_guide_understands(guide):
    r = ask(guide, "hello")
    for opt in r.followups[0].options:
        follow = ask(guide, opt.send)
        assert follow.kind == "answer", opt.send


def test_place_details_offer_next_steps(guide, router):
    r = ask(guide, "tell me about Milina")
    nxt = r.followups[0]
    assert nxt.id == "next" and [o.id for o in nxt.options] == ["drive", "walk", "transit"]
    assert nxt.options[0].send == "Directions by car to Milina"
    route = ask(guide, nxt.options[0].send)
    assert route.route is not None and route.route.mode == "driving"


def test_directions_mode_chip(guide, router):
    r = ask(guide, "How do I get to Milina?")
    assert r.kind == "clarify" and r.followups[0].id == "mode"
    walk = ask_with(guide, "How do I get to Milina?", mode=["walking"])
    assert walk.route.mode == "walking"
    assert next(o for o in walk.followups[0].options if o.id == "walking").selected


def test_transit_day_chip(guide):
    r = ask_with(guide, "bus to Port Town", when=["saturday"])  # TODAY 2026-07-15 is a Wednesday
    assert "Saturday 2026-07-18" in r.text
    assert r.followups[0].id == "when"


def test_cost_party_chip(guide):
    r = ask(guide, "How much for sunbeds at Golden Beach?")
    assert r.followups[0].id == "party"
    two = ask_with(guide, "How much for sunbeds at Golden Beach?", party=["2"])
    assert two.cost is not None and two.cost.party_size == 2


def test_event_kind_chip(guide):
    r = ask_with(guide, "what's on?", event_kind=["sport"])
    assert "Trail Race" in r.text and "Milina Feast" not in r.text
    assert [o.id for o in r.followups[0].options if o.selected] == ["sport"]


def test_rental_and_village_and_island_chips(guide):
    cars = ask_with(guide, "rent a car", rental_kind=["boat"])
    assert cars.kind == "unavailable"
    assert "boat rentals" in cars.text
    assert not cars.places
    ok = ask_with(guide, "rent a car", rental_kind=["scooter"])
    assert [p["id"] for p in ok.places] == ["test-rental"]
    assert [f.id for f in ask(guide, "which villages to visit?").followups] == [
        "village_type", "distance", "descriptions"]
    isl = ask_with(guide, "which islands can we visit?", island_trip=["day_trip"])
    assert [p["id"] for p in isl.places] == ["test-island"]  # ~19 km; Ferry Isle ~39 km


def test_every_answer_has_followups(guide):
    for msg in ("hello", "recommend a beach", "tell me about Milina", "How do I get to Milina?",
                "bus to Port Town", "what festivals are on?", "where is the nearest pharmacy?",
                "How much for sunbeds at Golden Beach?", "how do I get to Meteora", "asdfgh"):
        assert ask(guide, msg).followups, msg


# -- start screen -------------------------------------------------------------------

def test_start_topics_include_full_day_planner():
    from platania_guide.personalize import start_topics
    topics = {t["id"]: t for t in start_topics("en")}
    assert len(topics) == 16 and all(len(t["questions"]) <= 3 for k, t in topics.items() if k != "outing")
    assert [q["id"] for q in topics["outing"]["questions"]] == [
        "interests", "outing_hours", "outing_mode", "outing_distance", "outing_first_stop", "outing_stops", "when"]
    mode, distance, first_stop = topics["outing"]["questions"][2:5]
    assert [o["id"] for o in mode["options"]] == ["driving", "walking"]
    assert [o["label"] for o in distance["options"]] == [
        *(f"Up to {km} km by road" for km in (5, 10, 15, 20, 30, 40, 50, 60)),
        "5–15 km by road", "15–30 km by road", "30–60 km by road",
        "Any driving distance in the guide area"]
    assert [o["id"] for o in first_stop["options"]] == ["any", "1", "2", "5", "10", "15", "20", "30", "45"]
    assert [q["id"] for q in topics["restaurant"]["questions"]] == ["food", "distance", "order"]
    dessert = topics["dessert"]
    assert [o["id"] for o in dessert["questions"][0]["options"]] == ["pastry_shop", "bakery", "ice_cream"]
    dest = topics["transit"]["questions"][0]
    assert dest["id"] == "transit_dest" and dest["options"][1]["message"] == "Bus and boat connections to Skiathos"
    assert [o["id"] for o in topics["airport"]["questions"][1]["options"]] == ["driving", "public_transport"]


def test_start_messages_are_understood(guide):
    from platania_guide.personalize import start_topics
    for lang in ("en", "el"):
        for tp in start_topics(lang):
            msgs = [tp["message"]] + [o["message"] for q in tp["questions"] for o in q["options"] if o.get("message")]
            for m in msgs:
                r = ask(guide, m)
                assert r.kind in ("answer", "clarify", "unavailable", "out_of_area"), (lang, m, r.kind)
                assert r.kind != "refusal"


def test_order_nearest_first(guide):
    r = ask_with(guide, "Can you recommend a taverna?", order=["distance"])
    assert "best rating first" not in r.text and [p["id"] for p in r.places][0] == "sea-taverna"


def test_start_endpoint(client):
    data = client.get("/api/start?lang=el").json()
    assert data["title"].startswith("Τι θα θέλατε να κάνετε;") and data["topics"][0]["label"] == "Παραλίες"



def test_beach_access_choice(guide):
    hidden = ask_with(guide, "recommend a beach", beach_access=["foot_boat"])
    assert "hidden-cove" in [p["id"] for p in hidden.places]  # on foot: every beach within walking range
    assert "2.1 km on foot" in hidden.text and "road conditions" not in hidden.text  # walking-path distance
    assert "sturdy walking shoes" in " ".join(hidden.notes) and "water" in " ".join(hidden.notes)
    distance = next(f for f in hidden.followups if f.id == "distance")
    assert distance.question == "How far would you walk (there and back)?"
    assert [o.label for o in distance.options] == [
        "Up to 2 km round trip", "Up to 4 km round trip", "Up to 10 km round trip", "Up to 20 km round trip",
        "Up to 30 km round trip", "2–10 km round trip", "10–30 km round trip", "Any walk up to 30 km round trip"]
    assert hidden.maps[0].url.endswith("travelmode=walking")
    by_car = ask_with(guide, "recommend a beach", beach_access=["car"])
    assert "hidden-cove" not in [p["id"] for p in by_car.places] and by_car.places
    assert [f.id for f in by_car.followups] == ["beach_vibe", "beach_access", "distance", "beach_facility", "descriptions"]
    access = next(f for f in by_car.followups if f.id == "beach_access")
    assert [o.id for o in access.options] == ["car", "motorbike", "bicycle", "foot_boat", "boat", "any"]


def test_beaches_by_bicycle_show_climb_and_steepest_stretch(guide):
    r = ask_with(guide, "recommend a beach", beach_access=["bicycle"])
    assert "hidden-cove" not in [p["id"] for p in r.places]  # no road reaches it
    assert "2.6 km by bicycle, about 14 min, 120 m of climbing, steepest stretch about 12%" in r.text
    assert "helmet" in " ".join(r.notes) and r.maps[0].url.endswith("travelmode=bicycling")


def test_beaches_by_motorbike_and_by_boat(guide):
    moto = ask_with(guide, "recommend a beach", beach_access=["motorbike"])
    assert "3.3 km by motorbike, about 6 min" in moto.text and "helmets are required" in " ".join(moto.notes)
    boat = ask_with(guide, "recommend a beach", beach_access=["boat"])
    assert [p["id"] for p in boat.places] == ["golden-beach"]  # the only beach with a sea route
    assert "about 3.2 km by sea from the Platania jetty, about 13 min" in boat.text
    assert "life jackets" in " ".join(boat.notes) and "road conditions" not in boat.text


def test_stored_journeys_from_camp_need_no_router(guide, router):
    r = ask_with(guide, "recommend a beach", beach_access=["bicycle"])
    golden = next(line for line in r.text.splitlines() if "Golden Beach" in line)
    assert "4.4 km by bicycle, about 21 min, 210 m of climbing, steepest stretch about 14%" in golden
    assert not any(call[2] == "bicycle" and call[1] == (39.13, 23.29) for call in router.calls)


def test_beaches_near_a_village(guide):
    r = ask(guide, "beaches near Home Village")
    assert r.text.startswith("Beaches in and around Home Village")
    assert "hidden-cove" in [p["id"] for p in r.places]


def test_expand_search_keeps_other_preferences(guide):
    question = "beaches near Home Village"
    first = ask_with(guide, question, beach_vibe=["quiet"], distance=["short_drive"])
    expand = next(o for g in first.followups for o in g.options if o.id == "expand_distance")
    wider = ask(guide, question, context=first.context, browse=expand.browse)
    assert "in and around Home Village" not in wider.text
    assert "Agios Nikolaos Beach" in wider.text
    assert "Golden Beach" not in wider.text
    assert all(o.id != "expand_distance" for g in wider.followups for o in g.options)


def test_browse_more_results_and_open_exact_place(guide, monkeypatch):
    monkeypatch.setattr("platania_guide.guide.MAX_LIST", 1)
    question = "Can you recommend a taverna?"
    first = ask(guide, question)
    more = next(o for g in first.followups for o in g.options if o.id == "more_results")
    second = ask(guide, question, context=first.context, browse=more.browse)
    assert second.text.startswith("Showing results 2–2 of 2.")
    assert first.places[0]["id"] != second.places[0]["id"]
    previous = next(o for g in second.followups for o in g.options if o.id == "previous_results")
    assert ask(guide, question, browse=previous.browse).places == first.places
    detail = next(g.options[0] for g in second.followups if g.id == "descriptions")
    selected = ask(guide, question, context=second.context, browse=detail.browse)
    assert selected.places[0]["id"] == second.places[0]["id"]
    assert selected.context.last_place_id == second.places[0]["id"]
    assert ask(guide, question, browse={"place_id": "edge-601"}).kind == "out_of_area"


def test_distance_choices_include_limits_and_from_to_bands():
    from platania_guide.personalize import followups
    group = next(g for g in followups("beach", {}, "en") if g["id"] == "distance")
    labels = [o["label"] for o in group["options"]]
    assert labels[:2] == ["Up to 1 km", "Walking distance (up to 2 km)"]
    assert {"1–5 km", "5–15 km", "15–30 km", "Over 30 km", "Anywhere in the area"} <= set(labels)


def test_from_to_distance_band_filters_both_ends():
    from datetime import date
    from platania_guide.catalog.models import Place
    from platania_guide.personalize import matches
    beach = Place(id="b", category="beach", name_el="Π", name_en="B", lat=39.1, lon=23.2, checked_on=date(2026, 1, 1))
    for km, ok in ((0.5, False), (3.0, True), (6.0, False)):
        assert matches(beach, "beach", {"distance": ["1_5"]}, lambda p: km) is ok
    assert matches(beach, "beach", {"distance": ["30_plus"]}, lambda p: 45.0)


def test_organised_beaches_are_their_own_beach_type():
    from datetime import date
    from platania_guide.catalog.models import Place
    from platania_guide.personalize import matches
    day = date(2026, 1, 1)
    canteen = Place(id="c", category="beach", name_el="Κ", name_en="C", lat=39.1, lon=23.2, checked_on=day,
                    food_nearby=["canteen"])
    wild = Place(id="w", category="beach", name_el="Α", name_en="W", lat=39.1, lon=23.2, checked_on=day)
    near = lambda p: 1.0
    assert matches(canteen, "beach", {"beach_vibe": ["organised"]}, near)
    assert not matches(wild, "beach", {"beach_vibe": ["organised"]}, near)
    assert not matches(canteen, "beach", {"beach_vibe": ["quiet"]}, near)
    assert matches(wild, "beach", {"beach_vibe": ["quiet"]}, near)
    # umbrellas known only from dated evidence: the guide passes that check in
    assert matches(wild, "beach", {"beach_vibe": ["organised"]}, near, organised=lambda p: True)


def test_beach_kinds_do_not_overlap(guide):
    start = ask(guide, "Can you recommend a beach?")
    vibe = next(f for f in start.followups if f.id == "beach_vibe")
    assert [o.id for o in vibe.options] == ["organised", "taverna", "quiet", "any"]
    assert vibe.question == "What kind of beach do you prefer?"
    day = guide.today()
    for p in guide.catalog.by_category("beach"):  # each beach is exactly one kind
        kinds = [k for k in ("organised", "taverna", "quiet")
                 if matches(p, "beach", {"beach_vibe": [k]}, lambda _: 0.0,
                            organised=lambda b: guide.beach_organised(b, day))]
        assert len(kinds) == 1, (p.id, kinds)
    assert ask_with(guide, "Can you recommend a beach?", beach_vibe=["with_food"]).kind == "answer"  # old id still works


def test_beaches_on_foot_are_capped_at_a_30_km_round_trip():
    from datetime import date
    from platania_guide.catalog.models import Place
    from platania_guide.personalize import matches
    cove = Place(id="c", category="beach", name_el="Κ", name_en="Cove", lat=39.1, lon=23.2, checked_on=date(2026, 1, 1),
                 description_en="No road reaches it: get there on foot along a path or by boat.")
    on_foot = {"beach_access": ["foot_boat"]}
    assert matches(cove, "beach", on_foot, lambda p: 14.0)
    assert not matches(cove, "beach", on_foot, lambda p: 16.0)                      # over 30 km there and back
    assert not matches(cove, "beach", {**on_foot, "distance": ["30_plus"]}, lambda p: 40.0)  # old choice is capped too
    assert not matches(cove, "beach", {**on_foot, "distance": ["walk"]}, lambda p: 3.0)      # 4 km round trip


def test_beach_details_list_every_stored_way_of_getting_there(guide):
    r = ask(guide, "Tell me about Golden Beach")
    assert "Other ways to get there from" in r.text
    assert "4.4 km by bicycle, about 21 min, 210 m of climbing, steepest stretch about 14%" in r.text
    assert "about 3.2 km by sea from the Platania jetty" in r.text


def test_restaurant_phone_in_list_and_details(guide):
    details = ask(guide, "Tell me about Sea Taverna")
    assert "Phone +30 24230 00000." in details.text
    assert any(s.title == "Sea Taverna menu 2026" for s in details.sources)  # the phone's source is cited
    listing = ask(guide, "Can you recommend a taverna?")
    line = next(x for x in listing.text.splitlines() if "Sea Taverna" in x)
    assert "phone +30 24230 00000" in line


def test_phone_needs_source_and_date():
    import pytest
    from datetime import date
    from platania_guide.catalog.models import Place
    with pytest.raises(ValueError, match="phone needs"):
        Place(id="x", category="restaurant", name_el="Χ", name_en="X", lat=39.1, lon=23.2,
              checked_on=date(2026, 7, 1), phone="+30 24230 11111")


def test_boat_answers_give_the_sea_taxi_phone(guide):
    boat = ask_with(guide, "recommend a beach", beach_access=["boat"])
    assert "Sea taxi serving Platania: Isle Water Taxi, phone +30 690 000 0000" in " ".join(boat.notes)



def test_places_on_islands_have_no_road_distance(guide):
    from platania_guide.catalog.models import Place
    from platania_guide.guide import Origin
    island = guide.catalog.by_category("island")[0]
    shop = Place(id="isle-pharmacy", category="medical", name_el="Φαρμακείο", name_en="Isle pharmacy",
                 lat=island.lat + 0.01, lon=island.lon, checked_on=island.checked_on)
    o = guide.s.origin.default
    origin = Origin(id=o.id, name=o.name["en"], lat=o.lat, lon=o.lon, verified=True)
    assert guide.on_island(shop)
    assert guide.journey(origin, shop, "driving") is None  # never a road route to an island
    assert "across the sea" in guide.distance_text(origin, shop, "en")



def test_venue_types_suit_the_topic_and_the_catalog():
    from platania_guide.personalize import followups

    def options(topic, available, prefs=None):
        group = next((f for f in followups(topic, prefs or {}, "en", available) if f["id"] == "venue_features"), None)
        return [o["id"] for o in group["options"]] if group else None

    bar = options("bar", {"bar", "beach_bar", "cocktail_bar", "beach_club", "restaurant", "pizzeria"})
    assert bar == ["beach_bar", "cocktail_bar", "beach_club"]  # no pizzeria or bakery under bars
    assert options("bar", {"beach_bar"}) is None  # one choice narrows nothing: question left out
    assert options("bar", {"beach_bar"}, {"venue_features": ["nightclub"]}) == ["beach_bar", "nightclub"]  # keeps a choice made
    assert "bakery" not in options("restaurant", {"traditional_tavern", "seafood_restaurant", "bakery"})
