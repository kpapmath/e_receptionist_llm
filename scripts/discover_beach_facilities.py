#!/usr/bin/env python3
"""Produce a candidate-only coastal inventory from Overpass; never edit the catalog."""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import math
import sys
import time
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path
from tempfile import NamedTemporaryFile

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from platania_guide.catalog.importer import load_catalog_file  # noqa: E402
from platania_guide.config import get_settings  # noqa: E402
from platania_guide.geo import geodesic_distance_m  # noqa: E402
from platania_guide.text import search_key  # noqa: E402

DEFAULT_AREA = ("Δήμος (Νοτίου|Νότιου) Πηλίου|Δήμος Ζαγοράς[- –]*Μουρεσίου|Δήμος Βόλου|Δήμος Ρήγα Φεραίου"
                "|South Pelion|South Pilio|Zagora.?Mouresi|Volos|Rigas Feraios")
TAG_FILTERS = (
    '["natural"="beach"]', '["leisure"="beach_resort"]',
    '["amenity"~"^(bar|cafe|restaurant|parking|toilets|shower|dressing_room)$"]',
    '["tourism"~"^(hotel|resort|guest_house)$"]', '["emergency"="lifeguard"]',
    '["lifeguard"]',
)
RETRYABLE = {429, 500, 502, 503, 504}
ESTABLISHMENT_TAGS = (
    '["amenity"~"^(restaurant|fast_food|cafe|bar|pub|ice_cream|nightclub|food_court|marketplace)$"]',
    '["shop"~"^(bakery|pastry|confectionery|ice_cream|wine|deli|farm|honey)$"]',
    '["craft"~"^(winery|brewery|beekeeper|oil_mill)$"]',
    '["place"~"^(town|village|hamlet)$"]',
    '["tourism"~"^(hotel|resort|guest_house)$"]',
)


def query(bbox: tuple[float, ...], municipality: str, timeout: int, mode: str = "beaches",
          changed_since: str | None = None) -> str:
    box = ",".join(str(n) for n in bbox)
    regex = json.dumps(f"^({municipality})$", ensure_ascii=False)
    area = f'area["boundary"="administrative"]["name"~{regex}];area["boundary"="administrative"]["name:en"~{regex}];'
    tags = TAG_FILTERS if mode == "beaches" else ESTABLISHMENT_TAGS
    change = f'(newer:"{changed_since}T00:00:00Z")' if changed_since else ""
    filters = "".join(f"nwr{tag}(area.pelion)({box}){change};" for tag in tags)
    return f'[out:json][timeout:{timeout}];({area})->.pelion;({filters});out geom;'


def fetch(endpoint: str, request: str, cache: Path, ttl_hours: float, timeout: int, offline: bool) -> dict:
    key = hashlib.sha256(f"{endpoint}\n{request}".encode()).hexdigest()
    cached = cache / f"{key}.json"
    cache.mkdir(parents=True, exist_ok=True)
    with (cache / ".request.lock").open("a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if cached.exists() and (offline or time.time() - cached.stat().st_mtime < ttl_hours * 3600):
            return json.loads(cached.read_text(encoding="utf-8"))
        if offline:
            raise ValueError(f"No cached Overpass response at {cached}")
        marker = cache / ".last_request"
        with httpx.Client(timeout=timeout + 10, headers={"User-Agent": "CampingLouisa-PelionCatalog/1.0"}) as client:
            for attempt in range(3):
                if marker.exists():
                    time.sleep(max(0, 3 - (time.time() - marker.stat().st_mtime)))
                marker.touch()
                try:
                    response = client.post(endpoint, data={"data": request})
                    response.raise_for_status()
                    payload = response.json()
                    if not isinstance(payload.get("elements"), list) or payload.get("remark"):
                        raise ValueError(f"Incomplete Overpass response: {payload.get('remark', 'missing elements')}")
                    break
                except (httpx.TransportError, httpx.HTTPStatusError) as exc:
                    if attempt == 2 or (isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code not in RETRYABLE):
                        raise
                    retry_after = exc.response.headers.get("Retry-After", "") if isinstance(exc, httpx.HTTPStatusError) else ""
                    if retry_after.isdigit() and int(retry_after) > 60:
                        raise ValueError(f"Overpass requested a {retry_after}-second wait; retry later.") from exc
                    time.sleep(max(5 * 2**attempt, int(retry_after) if retry_after.isdigit() else 0))
        result = {"endpoint": endpoint, "retrieved_at": datetime.now(timezone.utc).isoformat(), "data": payload}
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=cache, delete=False) as tmp:
            json.dump(result, tmp, ensure_ascii=False)
        Path(tmp.name).replace(cached)
        return result


def geometries(element: dict) -> list[list[tuple[float, float]]]:
    if "lat" in element and "lon" in element:
        return [[(element["lat"], element["lon"])]]
    parts = [element.get("geometry", [])]
    parts.extend(member.get("geometry", []) for member in element.get("members", []))
    return [[(p["lat"], p["lon"]) for p in part if p is not None] for part in parts if part]


def geometry_distance(point: tuple[float, float], geometry: list[list[tuple[float, float]]]) -> float:
    """Approximate metre distance to a shoreline polyline for discovery, not verification."""
    metres = 111_195
    lon_scale = metres * math.cos(math.radians(point[0]))
    best = math.inf
    for part in geometry:
        xy = [((lon - point[1]) * lon_scale, (lat - point[0]) * metres) for lat, lon in part]
        for x, y in xy:
            best = min(best, math.hypot(x, y))
        for (x, y), (x2, y2) in zip(xy, xy[1:]):
            dx, dy = x2 - x, y2 - y
            length = dx * dx + dy * dy
            if length:
                fraction = max(0, min(1, -(x * dx + y * dy) / length))
                best = min(best, math.hypot(x + fraction * dx, y + fraction * dy))
    return best


def candidates(records, places, center, radius_m, threshold):
    features = []
    for element in records:
        geometry = geometries(element)
        points = [point for part in geometry for point in part]
        if not points or min(geodesic_distance_m(*center, *point) for point in points) > radius_m:
            continue
        tags = element.get("tags", {})
        external_id = f"{element['type']}/{element['id']}"
        point = points[0] if element["type"] == "node" else (
            sum(p[0] for p in points) / len(points), sum(p[1] for p in points) / len(points))
        features.append({"id": external_id, "url": f"https://www.openstreetmap.org/{external_id}", "tags": tags,
                         "latitude": point[0], "longitude": point[1], "geometry": geometry})
    beaches = [feature for feature in features if feature["tags"].get("natural") == "beach"]
    names = [(p, {search_key(n) for n in [p.name_en, p.name_el, *p.aliases]}) for p in places]
    for feature in features:
        tags, point = feature["tags"], (feature["latitude"], feature["longitude"])
        keys = {search_key(tags[k]) for k in ("name", "name:el", "name:en") if tags.get(k)}
        matches = []
        for place, aliases in names:
            if ((tags.get("natural") == "beach") != (place.category == "beach")
                    or geodesic_distance_m(*point, place.lat, place.lon) > 700):
                continue
            similarity = max((SequenceMatcher(None, key, alias).ratio() for key in keys for alias in aliases), default=0)
            explicit = bool((place.beach_profile and place.beach_profile.map_id == feature["id"])
                            or (place.establishment and any(item.provider == "openstreetmap"
                                and item.external_id == feature["id"] for item in place.establishment.external_ids)))
            if similarity >= .8 or explicit:
                matches.append({"place_id": place.id, "name_similarity": round(similarity, 2), "external_id_match": explicit})
        feature["catalog_candidates"] = sorted(matches, key=lambda match: (
            not match["external_id_match"], -match["name_similarity"], match["place_id"]))
        if tags.get("natural") != "beach":
            nearby = [(geometry_distance(point, beach["geometry"]), beach["id"]) for beach in beaches]
            feature["beach_candidates"] = [{"map_id": beach_id, "distance_m": round(distance)}
                                           for distance, beach_id in sorted(nearby) if distance <= threshold]
    return features


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--endpoint", default="https://overpass-api.de/api/interpreter")
    parser.add_argument("--bbox", nargs=4, type=float, default=(39.04, 22.88, 39.62, 23.42), metavar=("S", "W", "N", "E"))
    parser.add_argument("--municipality", default=DEFAULT_AREA, help="OSM municipality name regular expression")
    parser.add_argument("--timeout", type=int, default=45)
    parser.add_argument("--cache", type=Path, default=Path("data/cache/overpass"))
    parser.add_argument("--cache-hours", type=float, default=168)
    parser.add_argument("--offline", action="store_true", help="use a cached response without a network request")
    parser.add_argument("--catalog", type=Path, default=Path("data/seed/places.yaml"))
    parser.add_argument("--mode", choices=("beaches", "establishments"), default="beaches")
    parser.add_argument("--changed-since", type=datetime.fromisoformat, help="optional incremental cutoff (YYYY-MM-DD)")
    args = parser.parse_args()
    south, west, north, east = args.bbox
    if not (-90 <= south < north <= 90 and -180 <= west < east <= 180 and 1 <= args.timeout <= 120
            and args.cache_hours >= 0):
        parser.error("invalid bounding box, timeout, or cache age")
    settings = get_settings()
    center = (settings.region.center.lat, settings.region.center.lon)
    try:
        since = args.changed_since.date().isoformat() if args.changed_since else None
        result = fetch(args.endpoint, query(tuple(args.bbox), args.municipality, args.timeout, args.mode, since),
                       args.cache, args.cache_hours, args.timeout, args.offline)
        places = load_catalog_file(args.catalog).places
        print(json.dumps({"attribution": "© OpenStreetMap contributors, ODbL",
                          "status": "unverified_candidates", "mode": args.mode, "endpoint": result["endpoint"],
                          "retrieved_at": result["retrieved_at"],
                          "features": candidates(result["data"]["elements"], places, center, settings.radius_m,
                                                 settings.beaches.candidate_distance_m)},
                         ensure_ascii=False, indent=2))
    except (httpx.HTTPError, OSError, ValueError) as exc:
        print(f"Beach discovery failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
