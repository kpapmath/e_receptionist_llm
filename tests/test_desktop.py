"""Desktop app helpers that need no window: which pop-up pages get the full-window photo viewer."""

import pytest

import desktop
from platania_guide.maps import photos_url


@pytest.mark.parametrize("url", [
    photos_url("Platania beach"),
    "https://www.google.com/search?q=Platania+beach+Pelion+Greece&udm=2&sei=abc",
    "https://www.google.gr/search?tbm=isch&q=Milopotamos",
])
def test_image_searches_get_the_photo_viewer(url):
    assert desktop.is_image_search(url)


@pytest.mark.parametrize("url", [
    "https://www.google.com/search?q=Platania",                 # web results, not images
    "https://www.google.com/maps/dir/?api=1&destination=39.1,23.2",
    "https://consent.google.com/m?continue=https://www.google.com/search?udm=2",
    "https://www.google.com/sorry/index?continue=https://www.google.com/search%3Fudm%3D2",
    "https://evil.example/search?udm=2",
    "not a url",
])
def test_other_pages_are_left_alone(url):
    assert not desktop.is_image_search(url)


def test_photo_script_carries_the_labels_safely():
    js = desktop.photo_js({"loading": 'Φόρτωση "φωτο"…', "more": "▦ More"})
    assert "__LABELS__" not in js
    assert '"loading": "Φόρτωση \\"φωτο\\"…"' in js
