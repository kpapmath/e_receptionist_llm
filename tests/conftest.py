"""Shared fixtures: a synthetic catalog around the configured centre, a fake router, a fixed date."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from platania_guide.catalog.importer import write_snapshot
from platania_guide.catalog.models import (CatalogFile, Connection, Event, Notice, OpeningHours, MenuItem, Photo, Place, PlaceRoute,
                                           Price, Rating, Source, Timetable)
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
def settings(tmp_path):
    s = load_settings()
    s = s.model_copy(deep=True)
    photos = tmp_path / "photos"
    photos.mkdir()
    (photos / "old-grill.jpg").write_bytes(b"\xff\xd8\xff\xe0fake-jpeg")
    s.catalog.photos_dir = str(photos)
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
               phone="+30 24230 00000", phone_source_id="menu", phone_checked_on=date(2026, 7, 1),
               aliases=["Thalassa taverna", "Ταβέρνα Θάλασσα"], access_lat=39.1452, access_lon=23.2802,
               ratings=[Rating(source="Tripadvisor", value=4.2, count=31, url="https://example.org/ta",
                               checked_on=date(2026, 7, 1))],
               menu=[MenuItem(section="starter", name_en="Saganaki cheese", name_el="Σαγανάκι", price_eur=8,
                              checked_on=date(2026, 6, 1)),
                     MenuItem(section="starter", name_en="Tzatziki", name_el="Τζατζίκι", price_eur=6.5,
                              checked_on=date(2026, 6, 1)),
                     MenuItem(section="drink", name_en="Beer", name_el="Μπύρα", price_eur=4, unit_en="0.5 l",
                              unit_el="0,5 λ.", checked_on=date(2026, 6, 1))],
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
               description_en="Grill house in the hills.", description_el="Ψησταριά στους λόφους.",
               photos=[Photo(file="old-grill.jpg", credit="Test Author", license="CC BY 4.0",
                             source_url="https://example.org/old-grill.jpg", checked_on=date(2026, 6, 1))],
               google_rating=4.7, google_reviews=312, google_checked_on=date(2026, 7, 1),
               menu=[MenuItem(section="meat", name_en="Lamb chops", name_el="Παϊδάκια", from_reviews=True,
                              checked_on=date(2026, 6, 1)),
                     MenuItem(section="salad", name_en="Village salad", name_el="Χωριάτικη", from_reviews=True,
                              checked_on=date(2026, 6, 1))],
               prices=[Price(kind="food", item_en="Grill plate", item_el="Πιάτο σχάρας", low_eur=9, high_eur=12,
                             unit="per_person", source_id="old-menu", checked_on=date(2024, 5, 1),
                             valid_to=date(2024, 10, 1))]),
        _place("milina-photo-missing", "village", "Photo Hamlet", "Χωριουδάκι", 39.1700, 23.2300,
               photos=[Photo(file="not-there.jpg", credit="X", license="CC0", checked_on=date(2026, 6, 1))]),
        _place("test-island", "island", "Test Island", "Νησί Δοκιμής", 39.1625, 23.4906, aliases=["Testisland"],
               description_en="Island across the channel. Many beaches.",
               description_el="Νησί απέναντι. Πολλές παραλίες.",
               getting_there_en="Ferry from Volos, about 2 hours.", getting_there_el="Πλοίο από τον Βόλο, περίπου 2 ώρες."),
        _place("home-village", "village", "Home Village", "Χωριό Βάσης", *CENTER, aliases=["Homeville"]),
        _place("port-town", "village", "Port Town", "Πόλη Λιμάνι", 39.3620, 22.9420, aliases=["Porttown"]),
        _place("ferry-isle", "island", "Ferry Isle", "Νησί Πορθμείου", 39.1222, 23.7267, aliases=["Ferryisle"]),
        _place("test-rental", "rental", "Test Rentals", "Ενοικιάσεις Δοκιμής", 39.1500, 23.2650,
               rental_kinds=["car", "scooter"], description_en="Rental office. Tel. 123.",
               description_el="Γραφείο ενοικιάσεων. Τηλ. 123."),
        _place("test-trail", "trail", "Test Path", "Μονοπάτι Δοκιμής", 39.1450, 23.2700, access_kind="trailhead",
               trail_km=6.0, trail_minutes=135, trail_ascent_m=330, trail_difficulty="moderate",
               trail_end_lat=39.1637, trail_end_lon=23.2693, trail_url="https://example.org/trail-map",
               description_en="Old cobbled path.", description_el="Παλιό καλντερίμι."),
        _place("test-loop", "trail", "Test Loop", "Κυκλική Δοκιμής", 39.1450, 23.2700, access_kind="trailhead",
               trail_km=10.0, trail_via_lat=39.1780, trail_via_lon=23.2467),
        _place("test-kayak", "activity", "Test Kayak", "Καγιάκ Δοκιμής", 39.1410, 23.2760,
               description_en="Guided kayak trips.", description_el="Ξεναγήσεις με καγιάκ."),
        _place("test-airport", "airport", "Test Airport", "Αεροδρόμιο Δοκιμής", 39.2236, 22.9900,
               aliases=["Test airport"]),
        _place("hidden-cove", "beach", "Hidden Cove Beach", "Κρυφή Παραλία", 39.1430, 23.2620,
               description_en="Beach near Home Village. No road reaches it: get there on foot along a path or by boat.",
               description_el="Παραλία κοντά σε: Χωριό Βάσης. Δεν φτάνει δρόμος: πηγαίνετε με τα πόδια από μονοπάτι ή με σκάφος."),
        _place("golden-beach", "beach", "Golden Beach", "Χρυσή Ακτή", 39.1300, 23.2900, aliases=["Chrysi Akti"],
               food_nearby=["canteen"], food_source_id="menu",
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
        _place("health-centre", "medical", "Village Health Centre", "Κέντρο Υγείας Χωριού", 39.1660, 23.2190),
        _place("volos-hospital", "medical", "Volos Hospital", "Νοσοκομείο Βόλου", 39.3703, 22.9573,
               access_lat=39.3705, access_lon=22.9575, access_kind="entrance"),
        _place("village-atm", "atm", "Village ATM", "ATM Χωριού", 39.1500, 23.2600),
        _place("far-bank", "atm", "Town Bank", "Τράπεζα Πόλης", 39.3622, 22.9425),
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
    summer = dict(valid_from=date(2026, 6, 1), valid_to=date(2026, 9, 30))
    bus = dict(mode="bus", source_id="map", checked_on=date(2026, 6, 1), review_status="reviewed")
    connections = [
        Connection(id="bus-home", from_id="port-town", to_id="home-village", **bus,
                   summary_en="Tickets on board.", summary_el="Εισιτήρια στο λεωφορείο.", phone="24210 00000",
                   timetables=[Timetable(weekdays="01234", outbound=["12:30", "04:15"], inbound=["07:15"], **summer),
                               Timetable(weekdays="5", outbound=["12:30"], inbound=["15:15"], **summer)]),
        Connection(id="bus-milina", from_id="port-town", to_id="milina", **bus,
                   summary_en="Village bus.", summary_el="Λεωφορείο χωριού.",
                   timetables=[Timetable(weekdays="0123456", outbound=["14:30"], inbound=["16:30"], **summer)]),
        Connection(id="bus-airport", from_id="port-town", to_id="test-airport", **bus, duration_min=50,
                   duration_max=60, summary_en="Timed to flights.", summary_el="Με τις πτήσεις."),
        Connection(id="ferry-isle", mode="ferry", operator="Test Lines", from_id="port-town", to_id="ferry-isle",
                   duration_min=140, duration_max=230, summary_en="Daily in season.", summary_el="Καθημερινά.",
                   source_id="map", checked_on=date(2026, 6, 1)),
        Connection(id="taxi-isle", mode="sea_taxi", operator="Isle Water Taxi", from_id="home-village",
                   to_id="ferry-isle", phone="+30 690 000 0000",
                   summary_en="On request in summer.", summary_el="Κατόπιν συνεννόησης.",
                   source_id="map", checked_on=date(2026, 6, 1)),
    ]
    ev = dict(source_id="muni", checked_on=date(2026, 7, 1))
    events = [
        Event(id="milina-feast", kind="festival", name_en="Milina Feast", name_el="Πανηγύρι Μηλίνας",
              place_id="milina", start=date(2026, 7, 20), annual=True, **ev),
        Event(id="home-feast", kind="festival", name_en="Home Feast", name_el="Πανηγύρι Χωριού",
              place_id="home-village", start=date(2026, 7, 1), annual=True, **ev),
        Event(id="fruit-fest", kind="culture", name_en="Fruit Festival", name_el="Γιορτή Φρούτων",
              place_id="milina", start=date(2026, 8, 1), end=date(2026, 8, 10), annual=True, date_confirmed=False,
              when_en="Early August", when_el="Αρχές Αυγούστου", **ev),
        Event(id="trail-race", kind="sport", name_en="Trail Race", name_el="Ορεινός Αγώνας",
              place_id="milina", start=date(2026, 6, 1), annual=True, date_confirmed=False,
              description_en="Race with 23 km. (1,350 m) and 10 km courses. More.", description_el="Αγώνας 23 χλμ. και 10 χλμ.",
              **ev),
        Event(id="one-off", kind="culture", name_en="Old Concert", name_el="Παλιά Συναυλία",
              place_id="milina", start=date(2026, 7, 2), **ev),
    ]
    computed = dict(origin_id="camping-louisa", computed_on=date(2026, 7, 1))
    routes = [  # precomputed journeys from the default origin (scripts/compute_routes.py)
        PlaceRoute(place_id="golden-beach", mode="boat", distance_km=3.2, duration_min=12.7, method="sea_route", **computed),
        PlaceRoute(place_id="golden-beach", mode="bicycle", distance_km=4.4, duration_min=21, ascent_m=210,
                   descent_m=190, max_slope_pct=14.2, **computed),
    ]
    return CatalogFile(snapshot_date=date(2026, 7, 1), sources=sources, places=places, notices=notices,
                       connections=connections, events=events, routes=routes)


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

    def __init__(self, fail: bool = False, steps: list[str] | None = None):
        self.fail = fail
        self.steps = steps or ["Head north", "Turn right", "Arrive at destination"]
        self.calls: list[tuple] = []

    def available(self) -> bool:
        return not self.fail

    def route(self, origin, dest, mode, locale, elevation=False):
        self.calls.append((origin, dest, mode, locale))
        if self.fail:
            raise RouteUnavailable("down")
        km, minutes = {"driving": (3.4, 7), "motorbike": (3.3, 6), "bicycle": (2.6, 14)}.get(mode, (2.1, 28))
        result = RouteResult(mode, km, minutes, list(self.steps))
        if elevation:
            result.ascent_m, result.descent_m, result.max_slope_pct = 120.0, 40.0, 11.6
        return result


@pytest.fixture
def router() -> FakeRouter:
    return FakeRouter()


@pytest.fixture
def guide(settings, catalog, router) -> Guide:
    def names(text):
        return [(m.alias, m.place.id) for m in catalog.find_by_name(text)]
    return Guide(settings, catalog, RuleBasedExtractor(names), router, today=lambda: TODAY)
