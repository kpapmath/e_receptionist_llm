"""Shared fixtures: a synthetic catalog around the configured centre, a fake router, a fixed date."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from platania_guide.catalog.importer import write_snapshot
from platania_guide.catalog.models import CatalogFile, Notice, OpeningHours, Place, Price, Source
from platania_guide.catalog.repository import SqliteCatalog
from platania_guide.config import load_settings
from platania_guide.geo import destination_point
from platania_guide.guide import Guide
from platania_guide.llm import RuleBasedExtractor
from platania_guide.routing import RouteResult, RouteUnavailable

TODAY = date(2026, 7, 15)
CENTER = (39.14102, 23.27441)
CAMP = (39.1400, 23.2700)  # fixture campsite entrance, deliberately different from the centre


@pytest.fixture
def settings():
    s = load_settings()
    s = s.model_copy(deep=True)
    s.origin.default.lat, s.origin.default.lon = CAMP
    s.origin.default.verified = True
    s.llm.backend = "rules"
    return s


def _place(pid, cat, name_en, name_el, lat, lon, **kw) -> Place:
    return Place(id=pid, category=cat, name_en=name_en, name_el=name_el, lat=lat, lon=lon,
                 review_status=kw.pop("review_status", "reviewed"), checked_on=kw.pop("checked_on", date(2026, 6, 1)),
                 source_id=kw.pop("source_id", "map"), **kw)


def fixture_catalog() -> CatalogFile:
    at = lambda km, bearing=90: destination_point(CENTER[0], CENTER[1], bearing, km * 1000)  # noqa: E731
    biz = dict(source_id="menu", checked_on=date(2026, 6, 1))
    places = [
        _place("camping-louisa", "campsite", "Camping Louisa", "Κάμπινγκ Λουίζα", *CAMP, aliases=["campsite", "Louisa"]),
        _place("sea-taverna", "restaurant", "Sea Taverna", "Ταβέρνα Θάλασσα", 39.1450, 23.2800,
               aliases=["Thalassa taverna", "Ταβέρνα Θάλασσα"], access_lat=39.1452, access_lon=23.2802,
               access_kind="parking",
               hours=[OpeningHours(season_start="05-01", season_end="10-15", opens="12:00", closes="23:30", **biz),
                      OpeningHours(season_start="10-16", season_end="04-30", closed=True, **biz)],
               prices=[
                   Price(kind="food", item_en="Main course", item_el="Κυρίως πιάτο", low_eur=14, high_eur=18,
                         unit="per_person", valid_from=date(2026, 5, 1), valid_to=date(2026, 10, 15), **biz),
                   Price(kind="drink", item_en="Drink", item_el="Ποτό", low_eur=4, high_eur=6, unit="per_item",
                         valid_from=date(2026, 5, 1), valid_to=date(2026, 10, 15), **biz),
                   Price(kind="parking", item_en="Parking", item_el="Στάθμευση", low_eur=6, high_eur=6,
                         unit="per_vehicle", valid_from=date(2026, 5, 1), valid_to=date(2026, 10, 15), **biz),
               ]),
        _place("old-grill", "restaurant", "Old Grill", "Παλιά Ψησταριά", 39.1500, 23.2600,
               prices=[Price(kind="food", item_en="Grill plate", item_el="Πιάτο σχάρας", low_eur=9, high_eur=12,
                             unit="per_person", source_id="old-menu", checked_on=date(2024, 5, 1),
                             valid_to=date(2024, 10, 1))]),
        _place("golden-beach", "beach", "Golden Beach", "Χρυσή Ακτή", 39.1300, 23.2900, aliases=["Chrysi Akti"],
               prices=[Price(kind="beach_equipment", item_en="Two sunbeds and umbrella",
                             item_el="Δύο ξαπλώστρες και ομπρέλα", low_eur=10, high_eur=15, unit="per_set",
                             people_per_unit=2, **biz)]),
        _place("closed-cove", "beach", "Hidden Cove", "Κρυφός Όρμος", 39.1200, 23.2500, access_kind="trailhead"),
        _place("agios-nikolaos-beach", "beach", "Agios Nikolaos Beach", "Παραλία Αγίου Νικολάου", 39.1600, 23.3000,
               aliases=["Agios Nikolaos", "Άγιος Νικόλαος"]),
        _place("agios-nikolaos-village", "village", "Agios Nikolaos Village", "Χωριό Άγιος Νικόλαος", 39.1800, 23.2000,
               aliases=["Agios Nikolaos", "Άγιος Νικόλαος"]),
        _place("milina", "village", "Milina", "Μηλίνα", 39.1653, 23.2183),
        _place("edge-599", "attraction", "Edge Tower 59.9", "Πύργος 59,9", *at(59.9), aliases=["tower a"]),
        _place("edge-600", "attraction", "Edge Tower 60.0", "Πύργος 60,0", *at(60.0, 0), aliases=["tower b"]),
        _place("edge-601", "attraction", "Edge Tower 60.1", "Πύργος 60,1", *at(60.1, 180), aliases=["tower c"]),
        _place("meteora", "attraction", "Meteora", "Μετέωρα", 39.7217, 21.6306),
        _place("unverified-bar", "bar", "Sunset Bar", "Μπαρ Ηλιοβασίλεμα", 39.1420, 23.2750,
               review_status="unverified"),
    ]
    sources = [
        Source(id="map", url="https://www.openstreetmap.org/copyright", title="OpenStreetMap", kind="map",
               checked_on=date(2026, 6, 1)),
        Source(id="menu", url="https://example.org/sea-taverna/menu.pdf", title="Sea Taverna menu 2026",
               kind="business", checked_on=date(2026, 6, 1), published_on=date(2026, 4, 20)),
        Source(id="old-menu", url="https://example.org/old-grill/menu", title="Old Grill menu 2024", kind="business",
               checked_on=date(2024, 5, 1)),
        Source(id="muni", url="https://dnpiliou.gov.gr/example-notice", title="South Pelion notice",
               kind="municipality", checked_on=date(2026, 7, 1), published_on=date(2026, 6, 30)),
    ]
    notices = [Notice(id="cove-closure", place_id="closed-cove", kind="closure", modes=["driving", "walking"],
                      title_en="Access path closed for repairs", title_el="Κλειστό μονοπάτι πρόσβασης λόγω εργασιών",
                      valid_from=date(2026, 7, 1), valid_to=date(2026, 7, 31), source_id="muni",
                      checked_on=date(2026, 7, 1))]
    return CatalogFile(snapshot_date=date(2026, 7, 1), sources=sources, places=places, notices=notices)


@pytest.fixture
def catalog_path(tmp_path: Path) -> Path:
    path = tmp_path / "catalog.sqlite"
    write_snapshot(fixture_catalog(), path)
    return path


@pytest.fixture
def catalog(catalog_path: Path) -> SqliteCatalog:
    return SqliteCatalog(catalog_path)


class FakeRouter:
    name = "fake"

    def __init__(self, fail: bool = False):
        self.fail = fail
        self.calls: list[tuple] = []

    def available(self) -> bool:
        return not self.fail

    def route(self, origin, dest, mode, locale):
        self.calls.append((origin, dest, mode, locale))
        if self.fail:
            raise RouteUnavailable("down")
        return RouteResult(mode, 3.4 if mode == "driving" else 2.1, 7 if mode == "driving" else 28,
                           ["Head north", "Turn right", "Arrive at destination"])


@pytest.fixture
def router() -> FakeRouter:
    return FakeRouter()


@pytest.fixture
def guide(settings, catalog, router) -> Guide:
    def names(text):
        return [(m.alias, m.place.id) for m in catalog.find_by_name(text)]
    return Guide(settings, catalog, RuleBasedExtractor(names), router, today=lambda: TODAY)
