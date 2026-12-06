"""Rentals, activities, trails and dated events."""

from datetime import date

import pytest

from platania_guide.catalog.importer import ImportErrorList, validate
from platania_guide.catalog.models import Event
from platania_guide.llm import RuleBasedExtractor, event_kinds

from .conftest import CENTER, TODAY, fixture_catalog
from .test_guide import ask


def test_rentals_list_what_can_be_hired(guide):
    r = ask(guide, "where can I rent a scooter?")
    assert r.text.startswith("Car, scooter, bike and boat rentals")
    line = next(ln for ln in r.text.splitlines() if "Test Rentals" in ln)
    assert "— Rental office — rents cars, scooters" in line
    el = ask(guide, "ενοικίαση αυτοκινήτου")
    assert "νοικιάζει αυτοκίνητα, σκούτερ" in el.text


@pytest.mark.parametrize("message", ["rental boats", "yacht charter", "where can I rent sailing boats?"])
def test_boat_queries_exclude_land_rentals(guide, message):
    response = ask(guide, message)
    assert response.kind == "unavailable"
    assert "boat rentals" in response.text
    assert not response.places
    assert next(option for option in response.followups[0].options if option.id == "boat").selected


def test_trails_show_length_time_and_difficulty(guide):
    r = ask(guide, "any trekking paths?")
    line = next(ln for ln in r.text.splitlines() if "Test Path" in ln)
    assert "6.0 km, about 2 h 15 min, +330 m ascent, moderate" in line
    assert any("yellow signs and red paint marks" in n for n in r.notes)
    d = ask(guide, "tell me about Test Path")
    assert "6.0 km, about 2 h 15 min, +330 m ascent, moderate." in d.text
    assert "6,0 χλμ., περίπου 2 h 15 min" in ask(guide, "Πες μου για το Μονοπάτι Δοκιμής").text


def test_trail_links_follow_the_trail_on_foot(guide):
    r = ask(guide, "any trekking paths?")
    by_label = {m.label: m.url for m in r.maps}
    path = by_label["Test Path: walking route"]
    assert "origin=39.145000,23.270000" in path and "destination=39.163700,23.269300" in path
    assert "travelmode=walking" in path
    loop = by_label["Test Loop: walking route"]
    assert "destination=39.145000,23.270000" in loop and "waypoints=39.178000,23.246700" in loop
    d = ask(guide, "tell me about Test Path")
    labels = [m.label for m in d.maps]
    assert labels == ["Test Path: walking route", "Test Path: trail map", "Test Path: drive to the start"]
    assert d.maps[1].url == "https://example.org/trail-map"


def test_activities(guide):
    r = ask(guide, "activities like kayak or diving?")
    assert r.text.startswith("Activities") and "Test Kayak" in r.text


def test_events_in_date_order_with_next_occurrence(guide):
    r = ask(guide, "what festivals are on?")  # TODAY 2026-07-15
    lines = [ln for ln in r.text.splitlines() if ln.startswith("• ")]
    assert lines[0].startswith("• 2026-07-20 — Milina Feast, Milina (3.4 km by road)")
    assert lines[1].startswith("• Early August — Fruit Festival")
    assert lines[2].startswith("• 2027-07-01 — Home Feast")  # this year's has passed
    assert "Old Concert" not in r.text and "Trail Race" not in r.text  # past one-off; sports filtered out
    assert any("church calendar" in n for n in r.notes)
    assert any("milina" in m.url or m.label == "Milina" for m in r.maps)
    assert r.facebook_review_searches[0].label == "Find Facebook reviews for Milina Feast"
    assert len(r.facebook_review_searches) == len(lines)


def test_sport_events_show_unannounced_date(guide):
    r = ask(guide, "any sport events or races?")
    assert "2027 date not announced yet (last held 2026-06-01; ask the organiser) — Trail Race" in r.text
    assert "Race with 23 km. (1,350 m) and 10 km courses" in r.text
    assert "Milina Feast" not in r.text


def test_event_next_dates():
    e = Event(id="x", kind="festival", name_en="X", name_el="Χ", place_id="p", start=date(2027, 6, 29),
              end=date(2027, 6, 30), annual=True, source_id="s", checked_on=date(2026, 12, 6))
    assert e.next_dates(date(2026, 12, 6)) == (date(2027, 6, 29), date(2027, 6, 30))
    assert e.next_dates(date(2027, 6, 30)) == (date(2027, 6, 29), date(2027, 6, 30))
    assert e.next_dates(date(2027, 7, 1)) == (date(2028, 6, 29), date(2028, 6, 30))
    once = e.model_copy(update={"annual": False})
    assert once.next_dates(date(2027, 7, 1)) is None


def test_event_kinds_from_message():
    assert event_kinds("any sport events?") == {"sport"}
    assert event_kinds("πανηγύρια") == {"festival", "culture"}
    assert event_kinds("what's on?") == set()


def test_extractor_categories():
    ex = RuleBasedExtractor()
    assert ex.extract("rent a boat", TODAY).category == "rental"
    assert ex.extract("rent a boat", TODAY).intent == "recommend"
    assert ex.extract("sea kayak tours", TODAY).category == "activity"
    assert ex.extract("swim race in Milina", TODAY).category == "event"
    assert ex.extract("hiking trails", TODAY).category == "trail"
    assert ex.extract("where is the location of the beach", TODAY).category == "beach"


def test_event_validation():
    cat = fixture_catalog()
    cat.events[0].place_id = "nowhere"
    with pytest.raises(ImportErrorList, match="event milina-feast: unknown place nowhere"):
        validate(cat, CENTER, 60_000)
