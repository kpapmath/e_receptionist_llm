"""The ratings script edits only the google_* lines of the target place block."""

import importlib.util
from pathlib import Path

import yaml

_spec = importlib.util.spec_from_file_location(
    "google_ratings", Path(__file__).resolve().parent.parent / "scripts" / "google_ratings.py")
google_ratings = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(google_ratings)

YAML = """places:
  # comment kept
  - id: a
    category: restaurant
    google_rating: 3.1
    name_en: A

  - id: b
    category: cafe
    name_en: B
"""


def test_set_fields_replaces_and_inserts():
    out = google_ratings.set_fields(YAML, "a", {"google_rating": 4.6, "google_reviews": 88,
                                                "google_checked_on": "2026-12-06"})
    out = google_ratings.set_fields(out, "b", {"google_rating": 4.2, "google_reviews": 5,
                                               "google_checked_on": "2026-12-06"})
    assert "# comment kept" in out and "3.1" not in out
    places = {p["id"]: p for p in yaml.safe_load(out)["places"]}
    assert places["a"]["google_rating"] == 4.6 and places["a"]["name_en"] == "A"
    assert places["b"]["google_reviews"] == 5 and places["b"]["name_en"] == "B"
