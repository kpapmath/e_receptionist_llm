from dataclasses import replace
from datetime import date
import json
from pathlib import Path
import sqlite3

import pytest

from platania_guide.catalog.beaches import BeachRules, FacilityEvidence, facility_status
from platania_guide.catalog.establishments import EstablishmentFact, EstablishmentProfile, PROVIDERS, effective_facts
from platania_guide.catalog.importer import build_catalog, load_catalog_file, write_snapshot
from platania_guide.catalog.repository import SqliteCatalog
from platania_guide.catalog.review_analytics import LocalReviewExport, analyze
from platania_guide.config import get_settings
from platania_guide.guide import Guide
from platania_guide.llm import RuleBasedExtractor
from platania_guide.schemas import ChatRequest

TODAY = date(2026, 12, 6)
SEED = Path("data/seed/places.yaml")


def make_reviews(tmp_path):
    path = tmp_path / "reviews.jsonl"
    base = {"place_id": "kritsa-portaria", "provider": "first_party", "consent_for_sentiment": True,
            "consent_for_aggregate_display": True, "published_at": "2026-11-06", "expires_at": "2027-01-01",
            "original_language": "en", "rating": 4}
    rows = [dict(base, id=str(i), text=text) for i, text in enumerate(
        ["Food was great.", "Food was terrible.", "Food was delicious.", "Food was served."])]
    rows.append(dict(base, id="denied", text="Terrible food", provider="google"))
    rows.append(dict(base, id="unconsented", text="Terrible food", consent_for_aggregate_display=False))
    rows.append(dict(base, id="expired", text="Terrible food", expires_at="2026-12-01"))
    path.write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
    return LocalReviewExport(path)


def test_review_consent_deny_and_multilingual(tmp_path, monkeypatch):
    item, = analyze(make_reviews(tmp_path), TODAY)
    assert (item.sample_size, item.positive, item.negative, item.neutral, item.unscored) == (4, 2, 1, 0, 1)
    assert item.mean_rating == 4 and item.aspects["food_quality"]["positive"] == 2
    assert "delicious" not in item.model_dump_json()
    assert analyze(make_reviews(tmp_path), date(2027, 1, 1)) == []
    monkeypatch.setitem(PROVIDERS, "first_party", replace(PROVIDERS["first_party"], can_compute_sentiment=False))
    with pytest.raises(ValueError):
        analyze(make_reviews(tmp_path), TODAY)


def test_new_catalog_preserves_ids_and_omits_legacy_review_content(tmp_path):
    settings = get_settings()
    center = (settings.region.center.lat, settings.region.center.lon)
    path = tmp_path / "catalog.sqlite"
    raw = tmp_path / "approved.json"
    raw.write_text(json.dumps([r.model_dump(mode="json") for r in analyze(make_reviews(tmp_path), TODAY)]))
    build_catalog(SEED, path, center, settings.radius_m, allow_unverified=True, review_insights_path=raw,
                  include_ratings=False)
    catalog = SqliteCatalog(path)
    assert {p.id for p in catalog.all_places()} == {p.id for p in load_catalog_file(SEED).places}
    assert catalog.get("beach-kala-nera").beach_profile
    assert catalog.get("kritsa-portaria").review_insight.sample_size == 4
    with sqlite3.connect(path) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.execute("SELECT COUNT(*) FROM place_ratings").fetchone()[0] == 0
        assert db.execute("SELECT COUNT(*) FROM menu_items WHERE from_reviews").fetchone()[0] == 0
        assert db.execute("SELECT COUNT(*) FROM places WHERE google_rating IS NOT NULL").fetchone()[0] == 0
    assert b"Food was delicious" not in path.read_bytes()


def test_catalog_search_filters_and_heritage(tmp_path, router):
    path = tmp_path / "search.sqlite"
    catalog_file = load_catalog_file(SEED)
    item = next(p for p in catalog_file.places if p.id == "kritsa-portaria")
    item.establishment.facts.append(EstablishmentFact(attribute="diet:vegan", value=True,
        source_id=item.source_id, checked_on=TODAY, confidence=.9))
    write_snapshot(catalog_file, path)
    catalog = SqliteCatalog(path)
    extractor = RuleBasedExtractor(lambda msg: [(m.alias, m.place.id) for m in catalog.find_by_name(msg)])
    guide = Guide(get_settings(), catalog, extractor, router, today=lambda: TODAY)
    reply = guide.chat(ChatRequest(message="Vegan restaurants"))
    assert [p["id"] for p in reply.places] == ["kritsa-portaria"]
    no_match = guide.chat(ChatRequest(message="Gluten-free restaurants"))
    assert no_match.kind == "unavailable" and not no_match.places
    winery = guide.chat(ChatRequest(message="Where is a winery?"))
    assert any(p["id"] == "patistis-winery-argalasti" for p in winery.places)
    beach = guide.chat(ChatRequest(message="Organized beaches"))
    assert beach.places and all("equipped" in p["beach_facilities"]["classes"] for p in beach.places)


def test_unresolved_conflicts_are_unknown():
    common = dict(attribute="diet:vegan", checked_on=TODAY, confidence=.9)
    facts = EstablishmentProfile(facts=[EstablishmentFact(**common, source_id="A", value=True),
                                       EstablishmentFact(**common, source_id="B", value=False)])
    assert effective_facts(facts, TODAY, TODAY) == {}
    data = dict(attribute="sunbeds", method="operator", checked_on=TODAY, confidence=.9)
    conflict = facility_status([FacilityEvidence(**data, source_id="A", available=True),
                                FacilityEvidence(**data, source_id="B", available=False)], TODAY, TODAY, BeachRules())
    assert conflict["sunbeds"]["value"] is None and conflict["sunbeds"]["status"] == "conflict"


def test_snapshot_includes_review_site_ratings_by_default(tmp_path):
    settings = get_settings()
    path = tmp_path / "catalog.sqlite"
    build_catalog(SEED, path, (settings.region.center.lat, settings.region.center.lon), settings.radius_m,
                  allow_unverified=True)
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT COUNT(*) FROM place_ratings").fetchone()[0] > 0


def test_bar_searches(tmp_path, router):
    path = tmp_path / "bars.sqlite"
    write_snapshot(load_catalog_file(SEED), path)
    catalog = SqliteCatalog(path)
    extractor = RuleBasedExtractor(lambda msg: [(m.alias, m.place.id) for m in catalog.find_by_name(msg)])
    guide = Guide(get_settings(), catalog, extractor, router, today=lambda: TODAY)
    for message, language in (("beach bar", "en"), ("μπιτς μπαρ", "el")):  # a bar type, not a beach search
        reply = guide.chat(ChatRequest(message=message, language=language))
        assert reply.places and all(p["category"] == "bar" for p in reply.places), message
    drink = guide.chat(ChatRequest(message="Where can I have a drink?"))
    assert drink.kind == "answer" and drink.places and all(p["category"] == "bar" for p in drink.places)
    club = guide.chat(ChatRequest(message="nightclub"))  # none documented: all bars, with a note
    assert club.kind == "answer" and club.places and "No nightclub is listed yet" in club.text


def test_beach_rating_is_shown(tmp_path, router):
    path = tmp_path / "rated.sqlite"
    write_snapshot(load_catalog_file(SEED), path)
    catalog = SqliteCatalog(path)
    extractor = RuleBasedExtractor(lambda msg: [(m.alias, m.place.id) for m in catalog.find_by_name(msg)])
    guide = Guide(get_settings(), catalog, extractor, router, today=lambda: TODAY)
    reply = guide.chat(ChatRequest(message="Tell me about Fakistra beach"))
    assert "★ 4.8 on Google (via Wanderlog)" in reply.text
    assert "no rating yet" not in guide.chat(ChatRequest(message="Tell me about Lafkos")).text  # unrated villages stay quiet
