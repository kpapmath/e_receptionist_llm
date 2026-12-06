#!/usr/bin/env python3
"""Look up the Google Maps rating of every restaurant, café and bar in a catalog YAML.

Uses the Places API (New) Text Search with the key in GOOGLE_MAPS_API_KEY. Each place
is searched by name near its recorded position; matches farther than --max-km are
skipped. Without --write it only prints what it found, so you can check each match.

    export GOOGLE_MAPS_API_KEY=...
    python scripts/google_ratings.py                       # dry run, data/seed/places.yaml
    python scripts/google_ratings.py --write               # update google_* fields in place
    python scripts/google_ratings.py path/to/places.yaml --only argo-milina --write

The YAML is edited line by line, so comments and layout are kept. Then rebuild the
catalog with scripts/build_catalog.py.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from datetime import date
from pathlib import Path

import httpx
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from platania_guide.geo import geodesic_distance_m  # noqa: E402

URL = "https://places.googleapis.com/v1/places:searchText"
FIELDS = "places.displayName,places.formattedAddress,places.location,places.rating,places.userRatingCount"
RATED = {"restaurant", "cafe", "bar"}
GOOGLE_KEYS = ("google_rating", "google_reviews", "google_checked_on")


def search(client: httpx.Client, key: str, query: str, lat: float, lon: float) -> list[dict]:
    body = {"textQuery": query, "languageCode": "en", "maxResultCount": 5,
            "locationBias": {"circle": {"center": {"latitude": lat, "longitude": lon}, "radius": 5000.0}}}
    r = client.post(URL, json=body, headers={"X-Goog-Api-Key": key, "X-Goog-FieldMask": FIELDS})
    r.raise_for_status()
    return r.json().get("places", [])


def set_fields(text: str, place_id: str, values: dict[str, object]) -> str:
    """Replace the google_* lines of one place block, inserting them after its `category:` line."""
    lines = text.splitlines(keepends=True)
    start = next((i for i, ln in enumerate(lines) if ln.rstrip() == f"  - id: {place_id}"), None)
    if start is None:
        raise KeyError(place_id)
    end = start + 1
    while end < len(lines) and (lines[end].startswith("    ") or not lines[end].strip()):
        end += 1
    block = [ln for ln in lines[start:end] if not re.match(rf"    ({'|'.join(GOOGLE_KEYS)}):", ln)]
    at = next(i for i, ln in enumerate(block) if ln.startswith("    category:")) + 1
    block[at:at] = [f"    {k}: {v}\n" for k, v in values.items()]
    return "".join(lines[:start] + block + lines[end:])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("yaml", nargs="?", type=Path, default=Path("data/seed/places.yaml"))
    ap.add_argument("--write", action="store_true", help="update the YAML file (default: dry run)")
    ap.add_argument("--only", action="append", default=[], help="place id to look up (repeatable)")
    ap.add_argument("--max-km", type=float, default=3.0, help="reject matches farther than this from the record")
    args = ap.parse_args()

    key = os.environ.get("GOOGLE_MAPS_API_KEY")
    if not key:
        ap.error("set GOOGLE_MAPS_API_KEY (a key with the Places API (New) enabled)")
    text = args.yaml.read_text(encoding="utf-8")
    places = [p for p in yaml.safe_load(text)["places"]
              if p["category"] in RATED and (not args.only or p["id"] in args.only)]
    today = date.today().isoformat()
    updated = 0
    with httpx.Client(timeout=15) as client:
        for p in places:
            query = f"{p['name_en']} {p.get('name_el', '')} Pelion".strip()
            try:
                hits = search(client, key, query, p["lat"], p["lon"])
            except httpx.HTTPError as exc:
                print(f"  {p['id']}: request failed ({exc})", file=sys.stderr)
                continue
            near = [h for h in hits if "location" in h and geodesic_distance_m(
                p["lat"], p["lon"], h["location"]["latitude"], h["location"]["longitude"]) <= args.max_km * 1000]
            hit = next((h for h in near if h.get("rating") is not None), None)
            if hit is None:
                print(f"  {p['id']}: no rated match within {args.max_km:g} km")
                continue
            name = hit.get("displayName", {}).get("text", "?")
            print(f"  {p['id']}: {hit['rating']} ({hit.get('userRatingCount', 0)}) "
                  f"= {name}, {hit.get('formattedAddress', '')}")
            if args.write:
                text = set_fields(text, p["id"], {"google_rating": hit["rating"],
                                                  "google_reviews": hit.get("userRatingCount", 0),
                                                  "google_checked_on": today})
                updated += 1
    if args.write:
        args.yaml.write_text(text, encoding="utf-8")
        print(f"Updated {updated} of {len(places)} places in {args.yaml}")
    else:
        print("Dry run. Check each match above, then re-run with --write.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
