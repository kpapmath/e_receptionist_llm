"""Multiple-choice follow-ups: offered under list answers, applied when the guest clicks."""

from platania_guide.personalize import clean
from platania_guide.schemas import ChatContext

from .test_guide import ask
from .test_llm_api import client  # noqa: F401  (fixture)


def ask_with(guide, message, **prefs):
    return ask(guide, message, context=ChatContext(prefs=prefs))


def test_restaurant_answer_offers_food_and_distance(guide):
    r = ask(guide, "Can you recommend a taverna?")
    assert [f.id for f in r.followups] == ["food", "distance", "order"]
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
    assert "Nothing matches all your choices (Walking distance (up to 2 km)), so here is everything:" in walk.text
    assert walk.places  # falls back to the full list


def test_trail_length_choice(guide):
    r = ask_with(guide, "any trekking paths?", trail_length=["medium"])
    assert [p["id"] for p in r.places] == ["test-trail"]  # 6 km; the 10 km loop is "long"
    assert [f.id for f in r.followups] == ["trail_length", "trail_start"]


def test_outing_follows_interests(guide):
    r = ask_with(guide, "plan a day trip for us", interests=["walk", "food"])
    assert any(line.startswith("• Walking trail:") for line in r.text.splitlines())
    assert any(line.startswith("• Restaurant:") for line in r.text.splitlines())
    assert "Matching your choices: Walking, Food & tavernas." in r.text
    assert [f.id for f in r.followups] == ["interests", "distance"]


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
    assert "Nothing matches all your choices" in cars.text
    ok = ask_with(guide, "rent a car", rental_kind=["scooter"])
    assert [p["id"] for p in ok.places] == ["test-rental"]
    assert [f.id for f in ask(guide, "which villages to visit?").followups] == ["village_type", "distance"]
    isl = ask_with(guide, "which islands can we visit?", island_trip=["day_trip"])
    assert [p["id"] for p in isl.places] == ["test-island"]  # ~19 km; Ferry Isle ~39 km


def test_every_answer_has_followups(guide):
    for msg in ("hello", "recommend a beach", "tell me about Milina", "How do I get to Milina?",
                "bus to Port Town", "what festivals are on?", "where is the nearest pharmacy?",
                "How much for sunbeds at Golden Beach?", "how do I get to Meteora", "asdfgh"):
        assert ask(guide, msg).followups, msg


# -- start screen -------------------------------------------------------------------

def test_start_topics_have_up_to_three_questions():
    from platania_guide.personalize import start_topics
    topics = {t["id"]: t for t in start_topics("en")}
    assert len(topics) == 15 and all(len(t["questions"]) <= 3 for t in topics.values())
    assert [q["id"] for q in topics["restaurant"]["questions"]] == ["food", "distance", "order"]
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
    assert [p["id"] for p in hidden.places] == ["hidden-cove"]
    assert "(no road access)" in hidden.text
    by_car = ask_with(guide, "recommend a beach", beach_access=["car"])
    assert "hidden-cove" not in [p["id"] for p in by_car.places] and by_car.places
    assert [f.id for f in by_car.followups] == ["beach_vibe", "beach_access", "distance"]


def test_beaches_near_a_village(guide):
    r = ask(guide, "beaches near Home Village")
    assert r.text.startswith("Beaches in and around Home Village")
    assert "hidden-cove" in [p["id"] for p in r.places]
