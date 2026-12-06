from datetime import date

import pydantic
import pytest
import yaml

from platania_guide.catalog.importer import ImportErrorList, build_catalog, rollback, validate
from platania_guide.catalog.models import Photo, Price
from platania_guide.catalog.repository import SqliteCatalog
from platania_guide.costs import estimate
from platania_guide.freshness import hours_on, price_usable

from .conftest import CENTER, TODAY, fixture_catalog


def P(kind, low, high, unit, **kw):
    return Price(kind=kind, item_en=kind, item_el=kind, low_eur=low, high_eur=high, unit=unit,
                 source_id="s", checked_on=date(2026, 6, 1), **kw)


def test_plan_fixture_meal_drink_shared_parking():
    prices = [P("food", 14, 18, "per_person"), P("drink", 4, 6, "per_item"), P("parking", 6, 6, "per_vehicle")]
    est = estimate(["food", "drink", "parking"], prices, 2)
    assert (est.per_person_low, est.per_person_high) == (21, 27)
    assert not est.partial
    parking = est.lines[2]
    assert parking.shared and parking.group_low == 6


def test_per_set_allocation():
    # Sunbed sets for 2 people; a group of 3 needs 2 sets: 2*10/3 .. 2*15/3
    est = estimate(["beach_equipment"], [P("beach_equipment", 10, 15, "per_set", people_per_unit=2)], 3)
    assert (est.per_person_low, est.per_person_high) == (6, 10)


def test_partial_estimate_lists_missing():
    est = estimate(["food", "admission"], [P("food", 10, 12, "per_person")], 2)
    assert est.partial and est.missing == ["admission"]
    assert (est.per_person_low, est.per_person_high) == (10, 12)


def test_price_usability_rules():
    assert not price_usable(P("food", 1, 2, "per_person", is_sample=True), TODAY, TODAY, 365)
    assert not price_usable(P("food", 1, 2, "per_person", valid_to=date(2025, 10, 1)), TODAY, TODAY, 365)
    stale = Price(kind="food", item_en="x", item_el="x", low_eur=1, high_eur=2, unit="per_person",
                  source_id="s", checked_on=date(2024, 1, 1))
    assert not price_usable(stale, TODAY, TODAY, 365)
    assert price_usable(P("food", 1, 2, "per_person"), TODAY, TODAY, 365)


def test_seasonal_hours(catalog):
    taverna = catalog.get("sea-taverna")
    assert hours_on(taverna.hours, TODAY, TODAY, 180).state == "open"
    assert hours_on(taverna.hours, date(2026, 12, 1), TODAY, 180).state == "closed"
    assert hours_on(catalog.get("milina").hours, TODAY, TODAY, 180).state == "unknown"


def test_name_search_longest_match_and_ambiguity(catalog):
    ids = [m.place.id for m in catalog.find_by_name("how do I get to agios nikolaos beach")]
    assert ids[0] == "agios-nikolaos-beach"
    tied = catalog.find_by_name("tell me about Άγιος Νικόλαος")
    assert {m.place.id for m in tied} == {"agios-nikolaos-beach", "agios-nikolaos-village"}
    assert catalog.find_by_name("ΜΗΛΙΝΑ")[0].place.id == "milina"


def test_notices_respect_dates(catalog):
    assert catalog.notices_for("closed-cove", TODAY)
    assert not catalog.notices_for("closed-cove", date(2026, 8, 5))


def test_validation_rejects_unknown_source():
    cat = fixture_catalog()
    cat.places[1].prices[0].source_id = "nope"
    with pytest.raises(ImportErrorList):
        validate(cat, CENTER, 60_000)


def test_validation_reports_outside_radius():
    report = validate(fixture_catalog(), CENTER, 60_000)
    assert any(r.startswith("meteora") for r in report.outside_radius)
    assert any(r.startswith("edge-601") for r in report.outside_radius)
    assert not any(r.startswith("edge-600") for r in report.outside_radius)


def test_build_swap_and_rollback(tmp_path):
    cat = fixture_catalog()
    src = tmp_path / "cat.yaml"
    src.write_text(yaml.safe_dump(cat.model_dump(mode="json"), allow_unicode=True), encoding="utf-8")
    live = tmp_path / "live.sqlite"
    with pytest.raises(ImportErrorList, match="unverified"):
        build_catalog(src, live, CENTER, 60_000)
    build_catalog(src, live, CENTER, 60_000, allow_unverified=True)
    assert len(SqliteCatalog(live).all_places()) == len(cat.places)

    data = cat.model_dump(mode="json")
    data["places"], data["notices"], data["connections"], data["events"] = data["places"][:3], [], [], []
    src.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    build_catalog(src, live, CENTER, 60_000, allow_unverified=True)
    assert len(SqliteCatalog(live).all_places()) == 3
    rollback(live)
    assert len(SqliteCatalog(live).all_places()) == len(cat.places)


def test_corrupt_snapshot_is_rejected(tmp_path):
    bad = tmp_path / "bad.sqlite"
    bad.write_bytes(b"not a database")
    with pytest.raises(Exception):
        SqliteCatalog(bad)


def test_connection_to_unknown_place_is_rejected():
    cat = fixture_catalog()
    cat.connections[0].to_id = "nowhere"
    with pytest.raises(ImportErrorList, match="connection bus-home: unknown place nowhere"):
        validate(cat, CENTER, 60_000)


def test_departure_times_must_be_hh_mm():
    from platania_guide.catalog.models import Timetable
    with pytest.raises(pydantic.ValidationError):
        Timetable(valid_from=date(2026, 1, 1), valid_to=date(2026, 2, 1), outbound=["4.15"])


def test_photo_file_names_cannot_leave_the_folder():
    for bad in ["../secret.jpg", "a/b.jpg", "photo.svg", ".hidden.jpg"]:
        with pytest.raises(pydantic.ValidationError):
            Photo(file=bad, credit="x", license="CC0", checked_on=date(2026, 1, 1))


def test_missing_photo_file_is_a_warning(tmp_path):
    report = validate(fixture_catalog(), CENTER, 60_000, photos_dir=tmp_path)
    assert any("not-there.jpg not found" in w for w in report.warnings)
