import math

import pytest

from platania_guide.geo import destination_point, geodesic_distance_m, within_radius
from platania_guide.text import contains_greek, fold, search_key

CENTER = (39.14102, 23.27441)


def haversine(a, b):
    r = 6371008.8
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp, dl = p2 - p1, math.radians(b[1] - a[1])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def test_geodesic_close_to_haversine():
    volos = (39.3620, 22.9420)
    d = geodesic_distance_m(*CENTER, *volos)
    assert abs(d - haversine(CENTER, volos)) / d < 0.005
    assert 37_000 < d < 40_000


def test_zero_distance():
    assert geodesic_distance_m(*CENTER, *CENTER) == 0.0


@pytest.mark.parametrize("bearing", [0, 45, 90, 180, 270])
def test_direct_inverse_roundtrip(bearing):
    lat, lon = destination_point(*CENTER, bearing, 60_000)
    assert geodesic_distance_m(*CENTER, lat, lon) == pytest.approx(60_000, abs=0.001)


@pytest.mark.parametrize("km,expected", [(59.9, True), (60.0, True), (60.1, False)])
def test_radius_boundary(km, expected):
    lat, lon = destination_point(*CENTER, 123, km * 1000)
    assert within_radius(geodesic_distance_m(*CENTER, lat, lon), 60_000) is expected


def test_search_key_matches_scripts_and_variants():
    assert search_key("Τσαγκαράδα") == search_key("Tsagarada") == search_key("Tsangarada") == search_key("Tsagkarada")
    assert search_key("Μηλίνα") == search_key("Milina") == search_key("MILÍNA")
    assert search_key("Αργαλαστή") == search_key("Argalasti")
    assert search_key("Πλατανιάς") == search_key("Platanias")
    assert search_key("Μακρινίτσα") == search_key("Makrynitsa")


def test_fold_and_greek_detection():
    assert fold("Πλατανιά") == "πλατανια"
    assert contains_greek("πού είναι") and not contains_greek("where is")
