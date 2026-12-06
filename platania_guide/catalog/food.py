"""Beaches "with taverna": a restaurant, café/canteen or bar within 1 km of the beach.

Worked out when the catalog is loaded, from the catalog's own eateries (straight-line distance),
so a new taverna in the catalog marks the beaches around it without editing them. Places the
catalog does not list (a canteen on the sand) are recorded on the beach as food_nearby.
"""

from __future__ import annotations

from ..geo import geodesic_distance_m
from .models import Place

FOOD_NEAR_BEACH_KM = 1.0
EATERY_CATEGORIES = ("restaurant", "cafe", "bar")


def link_food(places: dict[str, Place], max_km: float = FOOD_NEAR_BEACH_KM) -> None:
    """Fill food_places on every beach: catalog eateries within max_km, nearest first."""
    eateries = [p for p in places.values() if p.category in EATERY_CATEGORIES]
    for beach in places.values():
        if beach.category != "beach":
            continue
        near = sorted((geodesic_distance_m(beach.lat, beach.lon, e.lat, e.lon), e.id) for e in eateries)
        beach.food_places = [pid for m, pid in near if m <= max_km * 1000]
