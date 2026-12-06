"""Link nearby catalog restaurants to beaches using their mapped beach points.

A source can establish a beach association directly through food_nearby, including
canteens and beach bars without standalone catalog records.
"""

from __future__ import annotations

from ..geo import geodesic_distance_m
from .models import Place

FOOD_NEAR_BEACH_KM = 0.3


def link_food(places: dict[str, Place], max_km: float = FOOD_NEAR_BEACH_KM) -> None:
    """Link reviewed restaurants within max_km, nearest first."""
    eateries = [p for p in places.values() if p.category == "restaurant" and p.review_status == "reviewed"]
    for beach in places.values():
        if beach.category != "beach":
            continue
        near = sorted((geodesic_distance_m(beach.lat, beach.lon, e.lat, e.lon), e.id) for e in eateries)
        beach.food_places = [pid for m, pid in near if m <= max_km * 1000]
