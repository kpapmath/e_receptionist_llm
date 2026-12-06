#!/usr/bin/env python3
"""Precompute journeys from Camping Louisa to every place, for every way of travelling.

For each place in the 60 km area the local Valhalla router gives the distance and time by car,
motorbike, bicycle and on foot, with the climb, descent and steepest slope along the route from
SRTM terrain data (scripts/valhalla.sh elevation). Beaches also get a boat journey from the
Platania jetty: the shortest path over sea cells (about 200 m) of the same terrain tiles, so it
goes around capes instead of over land, with an estimated sea-taxi time.

    scripts/valhalla.sh serve                       # router running, with elevation tiles
    .venv/bin/python scripts/compute_routes.py      # writes data/seed/routes.yaml
    .venv/bin/python scripts/build_catalog.py data/seed/places.yaml --allow-unverified

build_catalog.py reads routes.yaml next to the catalog YAML. Re-run after moving places or
rebuilding the routing graph.
"""

from __future__ import annotations

import argparse
import heapq
import math
import mmap
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from platania_guide.catalog.importer import load_catalog_file  # noqa: E402
from platania_guide.config import get_settings  # noqa: E402
from platania_guide.geo import geodesic_distance_m, on_island, within_radius  # noqa: E402
from platania_guide.routing import RouteUnavailable, ValhallaRouter  # noqa: E402

LAND_MODES = ("driving", "motorbike", "bicycle", "walking")
JETTY = (39.1408, 23.2760)    # Platania jetty, where sea taxis leave on request (approximate)
BOAT_MAX_KM = 30.0            # longest sea route kept for a beach
BOAT_MIN_KM = 0.5             # beaches closer to the jetty than this are a walk, not a boat trip
BOAT_KMH = 25.0               # typical small-boat speed for the time estimate
CELL_DEG = 0.001              # sea grid: about 110 m north–south, 90 m east–west at 39°N
SHORE_SEARCH = 6              # a beach or the jetty may lie up to this many cells (~600 m) from open water
ELEVATION_DIR = ROOT / "data/valhalla/elevation_data"


class Terrain:
    """Heights from the 1-arc-second SRTM tiles (data/valhalla/elevation_data/N39/N39E023.hgt)."""

    def __init__(self, folder: Path = ELEVATION_DIR):
        self.folder, self.tiles = folder, {}

    def height(self, lat: float, lon: float) -> int | None:
        la, lo = math.floor(lat), math.floor(lon)
        key = (la, lo)
        if key not in self.tiles:
            path = self.folder / f"N{la:02d}" / f"N{la:02d}E{lo:03d}.hgt"
            if path.exists():
                with open(path, "rb") as fh:
                    self.tiles[key] = mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ)
            else:
                self.tiles[key] = None
        tile = self.tiles[key]
        if tile is None:
            return None
        row, col = round((la + 1 - lat) * 3600), round((lon - lo) * 3600)
        v = int.from_bytes(tile[(row * 3601 + col) * 2:(row * 3601 + col) * 2 + 2], "big", signed=True)
        return None if v == -32768 else v


class SeaGrid:
    """Shortest paths over sea cells (height 0 or below; the tiles include sea depths)."""

    def __init__(self, terrain: Terrain, south: float, west: float, north: float, east: float):
        self.south, self.west = south, west
        self.rows, self.cols = int((north - south) / CELL_DEG) + 1, int((east - west) / CELL_DEG) + 1
        self.sea = [[(terrain.height(*self.point(r, c)) or 1) <= 0 for c in range(self.cols)] for r in range(self.rows)]

    def point(self, r: int, c: int) -> tuple[float, float]:
        return self.south + r * CELL_DEG, self.west + c * CELL_DEG

    def nearest_sea(self, lat: float, lon: float, among: dict | None = None) -> tuple[int, int] | None:
        """The nearest sea cell to a point; with `among`, only cells in it (those reachable by boat)."""
        r0, c0 = round((lat - self.south) / CELL_DEG), round((lon - self.west) / CELL_DEG)
        cells = [(r, c) for r in range(r0 - SHORE_SEARCH, r0 + SHORE_SEARCH + 1)
                 for c in range(c0 - SHORE_SEARCH, c0 + SHORE_SEARCH + 1)
                 if 0 <= r < self.rows and 0 <= c < self.cols and self.sea[r][c]
                 and (among is None or (r, c) in among)]
        return min(cells, key=lambda rc: (rc[0] - r0) ** 2 + (rc[1] - c0) ** 2, default=None)

    def distances_km(self, start: tuple[int, int], max_km: float) -> dict[tuple[int, int], float]:
        """Sea distance from start to every sea cell within max_km (Dijkstra, 8 neighbours)."""
        dist = {start: 0.0}
        heap = [(0.0, start)]
        while heap:
            d, (r, c) = heapq.heappop(heap)
            if d > dist[(r, c)] or d > max_km:
                continue
            here = self.point(r, c)
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    nr, nc = r + dr, c + dc
                    if (dr or dc) and 0 <= nr < self.rows and 0 <= nc < self.cols and self.sea[nr][nc]:
                        nd = d + geodesic_distance_m(*here, *self.point(nr, nc)) / 1000
                        if nd < dist.get((nr, nc), math.inf):
                            dist[(nr, nc)] = nd
                            heapq.heappush(heap, (nd, (nr, nc)))
        return dist


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("yaml", nargs="?", type=Path, default=ROOT / "data/seed/places.yaml")
    ap.add_argument("--out", type=Path, help="default: routes.yaml next to the catalog YAML")
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    s = get_settings()
    router = ValhallaRouter(s)
    if not router.available():
        print("Valhalla is not answering: start it with scripts/valhalla.sh serve", file=sys.stderr)
        return 1
    o = s.origin.default
    origin = (o.lat, o.lon)
    cat = load_catalog_file(args.yaml)
    islands = [(p.lat, p.lon) for p in cat.places if p.category == "island"]
    places = [p for p in cat.places if p.category not in ("island", "campsite") and within_radius(
        geodesic_distance_m(s.region.center.lat, s.region.center.lon, p.lat, p.lon), s.radius_m)
        and not on_island(p.lat, p.lon, islands)]  # no road reaches places on Skiathos, Skopelos, Alonissos
    today = date.today().isoformat()

    def land(job):
        p, mode = job
        try:
            r = router.route(origin, p.route_point, mode, "en-GB", elevation=True)
        except RouteUnavailable:
            return None
        return {"origin_id": o.id, "place_id": p.id, "mode": mode, "distance_km": round(r.distance_km, 2),
                "duration_min": round(r.duration_min, 1), "ascent_m": r.ascent_m, "descent_m": r.descent_m,
                "max_slope_pct": r.max_slope_pct, "method": "valhalla", "computed_on": today}

    beaches = [p for p in places if p.category == "beach"]
    grid = SeaGrid(Terrain(), JETTY[0] - 0.3, JETTY[1] - 0.45, JETTY[0] + 0.4, JETTY[1] + 0.25)
    jetty_cell = grid.nearest_sea(*JETTY)
    sea_km = grid.distances_km(jetty_cell, BOAT_MAX_KM) if jetty_cell else {}

    def boat(p):
        cell = grid.nearest_sea(p.lat, p.lon, among=sea_km)  # skips enclosed pockets of terrain noise
        km = sea_km.get(cell) if cell else None
        if km is None or km > BOAT_MAX_KM or geodesic_distance_m(*JETTY, p.lat, p.lon) / 1000 < BOAT_MIN_KM:
            return None
        km = max(km, geodesic_distance_m(*JETTY, p.lat, p.lon) / 1000)  # never shorter than the straight line
        return {"origin_id": o.id, "place_id": p.id, "mode": "boat", "distance_km": round(km, 2),
                "duration_min": round(km / BOAT_KMH * 60 + 5, 1), "ascent_m": None, "descent_m": None,
                "max_slope_pct": None, "method": "sea_route", "computed_on": today}

    with ThreadPoolExecutor(args.workers) as pool:
        rows = list(pool.map(land, [(p, m) for p in places for m in LAND_MODES]))
        rows += [boat(p) for p in beaches]
    rows = [r for r in rows if r]
    out = args.out or args.yaml.with_name("routes.yaml")
    lines = ["# Generated by scripts/compute_routes.py: journeys from the default origin to each place.",
             "# Do not edit by hand; re-run the script instead.", "routes:"]
    for r in sorted(rows, key=lambda r: (r["place_id"], r["mode"])):
        fields = ", ".join(f"{k}: {'null' if v is None else v}" for k, v in r.items())
        lines.append(f"  - {{{fields}}}")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    by_mode = {m: sum(r["mode"] == m for r in rows) for m in (*LAND_MODES, "boat")}
    with_slope = sum(r["max_slope_pct"] is not None for r in rows)
    print(f"Wrote {out}: {len(rows)} journeys for {len(places)} places {by_mode}; {with_slope} with terrain data")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
