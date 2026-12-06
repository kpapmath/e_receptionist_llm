#!/usr/bin/env python3
"""Find openly licensed photos on Wikimedia Commons for catalog places and add them.

For each place in the chosen categories, Commons is searched for photos taken near
its position (geotagged files). Photos whose title mentions the place are preferred.
Only CC0, public-domain, CC BY and CC BY-SA files are accepted; each one is saved
(1200 px wide) in the photos directory with its author, licence and Commons page.

    python scripts/commons_photos.py                  # dry run: print the photo picked for each place
    python scripts/commons_photos.py --write          # download and add `photos:` to the YAML
    python scripts/commons_photos.py --only milina --write
    python scripts/commons_photos.py --skip skiathos  # leave out a bad match

Places that already have photos are skipped. Check every photo before release.
Then rebuild the catalog with scripts/build_catalog.py.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import unicodedata
from datetime import date
from pathlib import Path

import httpx
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from platania_guide.config import get_settings  # noqa: E402

API = "https://commons.wikimedia.org/w/api.php"
# Wikimedia's User-Agent policy asks automated clients for a descriptive name AND a way to
# contact the operator (a URL or e-mail): https://meta.wikimedia.org/wiki/User-Agent_policy
# Requests without contact details may be refused with 403. Pass yours with --contact or
# the WIKIMEDIA_CONTACT environment variable; it is sent only to Wikimedia.
UA_NAME = "PlataniaLocalGuide/1.0 (offline tourist guide photo fetcher)"
CATEGORIES = ("beach", "village", "island", "attraction")
RADIUS_M = {"beach": 1500, "village": 2000, "island": 6000, "attraction": 1500}
MAX_TEXT_MATCH_KM = 8  # a name-search hit must be geotagged within this distance, or have no coordinates
OK_LICENSE = re.compile(r"^(cc0|public domain|pd\b|cc by(-sa)? \d)", re.I)
SKIP_TITLE = re.compile(r"\b(map|karte|chart|logo|diagram|plan|sign|coat of arms|flag|svg)\b", re.I)


def fold(text: str) -> str:
    text = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in text if unicodedata.category(c) != "Mn")


def tokens(place: dict) -> list[str]:
    words = [place["name_en"], place["name_el"], *place.get("aliases", [])]
    out = set()
    for w in words:
        for part in re.split(r"[\s()\-–,]+", fold(w)):
            if len(part) >= 4 and part not in {"beach", "village", "island", "παραλια", "town", "pelion", "πηλιου"}:
                out.add(part)
    return sorted(out)


PROPS = {"prop": "imageinfo|coordinates", "iiprop": "url|extmetadata|mime|size", "iiurlwidth": 1200}


def _pages(client: httpx.Client, params: dict) -> list[dict]:
    r = client.get(API, params={"action": "query", "format": "json", **params, **PROPS})
    r.raise_for_status()
    data = r.json()
    if "error" in data:  # e.g. "search is too busy": treat as no results
        return []
    return list((data.get("query") or {}).get("pages", {}).values())


def candidates(client: httpx.Client, place: dict, radius: int) -> list[dict]:
    """Geotagged files near the place, plus files found by name (kept only if near or untagged)."""
    lat, lon = place["lat"], place["lon"]
    near = _pages(client, {"generator": "geosearch", "ggscoord": f"{lat}|{lon}", "ggsradius": radius,
                           "ggsnamespace": 6, "ggslimit": 50})
    query = f'"{place["name_en"].split(" (")[0]}" Pelion' if place["category"] != "island" else place["name_en"]
    named = _pages(client, {"generator": "search", "gsrsearch": f"{query} filetype:bitmap", "gsrnamespace": 6,
                            "gsrlimit": 20})
    from platania_guide.geo import geodesic_distance_m
    kept = []
    for p in named:
        c = (p.get("coordinates") or [None])[0]
        if c is None or geodesic_distance_m(lat, lon, c["lat"], c["lon"]) <= MAX_TEXT_MATCH_KM * 1000:
            kept.append(p)
    seen, out = set(), []
    for p in near + kept:
        if p.get("pageid") not in seen:
            seen.add(p.get("pageid"))
            out.append(p)
    return out


def clean(value: str | None) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", value or "")).strip()


def pick(pages: list[dict], place: dict) -> dict | None:
    names = tokens(place)
    best, best_score = None, -1
    for p in pages:
        info = (p.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata") or {}
        title = p.get("title", "")
        lic = clean((meta.get("LicenseShortName") or {}).get("value"))
        if info.get("mime") not in ("image/jpeg", "image/png", "image/webp") or not OK_LICENSE.match(lic):
            continue
        if SKIP_TITLE.search(title) or info.get("width", 0) < 800 or not info.get("thumburl"):
            continue
        text = fold(" ".join([title, clean((meta.get("ImageDescription") or {}).get("value")),
                              clean((meta.get("ObjectName") or {}).get("value")),
                              clean((meta.get("Categories") or {}).get("value"))]))
        if not any(n in text for n in names):
            continue  # nearby photos of other things (plants, sea life) are not photos of the place
        score = 2 if any(n in fold(title) for n in names) else 0
        score += 1 if info.get("width", 0) >= info.get("height", 1) else 0  # landscape fits the cards
        if score > best_score:
            artist = clean((meta.get("Artist") or {}).get("value")) or "Unknown author"
            best, best_score = {"title": title, "thumb": info["thumburl"], "page": info.get("descriptionurl"),
                                "credit": artist[:120], "license": lic}, score
    return best


def add_photo(text: str, place_id: str, entry: dict) -> str:
    """Insert a one-line `photos:` entry after the place's `category:` line, keeping comments and layout."""
    lines = text.splitlines(keepends=True)
    start = next(i for i, ln in enumerate(lines) if ln.rstrip() == f"  - id: {place_id}")
    at = next(i for i in range(start + 1, len(lines)) if lines[i].startswith("    category:")) + 1
    lines.insert(at, f"    photos: [{json.dumps(entry, ensure_ascii=False)}]\n")
    return "".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("yaml", nargs="?", type=Path, default=Path("data/seed/places.yaml"))
    ap.add_argument("--write", action="store_true", help="download photos and update the YAML (default: dry run)")
    ap.add_argument("--only", action="append", default=[], help="place id to process (repeatable)")
    ap.add_argument("--skip", action="append", default=[], help="place id to leave out (repeatable)")
    ap.add_argument("--contact", default=os.environ.get("WIKIMEDIA_CONTACT"),
                    help="your e-mail or project URL for the User-Agent (Wikimedia policy)")
    args = ap.parse_args()
    if not args.contact:
        ap.error("give --contact (e-mail or URL) or set WIKIMEDIA_CONTACT; Wikimedia asks bots to identify an operator")
    headers = {"User-Agent": f"{UA_NAME} contact: {args.contact}"}

    s = get_settings()
    photos_dir = s.resolve_path(s.catalog.photos_dir)
    text = args.yaml.read_text(encoding="utf-8")
    places = [p for p in yaml.safe_load(text)["places"]
              if p["category"] in CATEGORIES and not p.get("photos")
              and (not args.only or p["id"] in args.only) and p["id"] not in args.skip]
    today = date.today().isoformat()
    added = 0
    with httpx.Client(timeout=30, headers=headers, follow_redirects=True) as client:
        for p in places:
            try:
                found = pick(candidates(client, p, RADIUS_M[p["category"]]), p)
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code == 403:
                    print("Wikimedia refused the request (403). Check --contact, or try again later.", file=sys.stderr)
                    return 1
                print(f"  {p['id']}: Commons request failed ({exc})", file=sys.stderr)
                continue
            except httpx.HTTPError as exc:
                print(f"  {p['id']}: Commons request failed ({exc})", file=sys.stderr)
                continue
            if not found:
                print(f"  {p['id']}: no suitable openly licensed photo nearby")
                continue
            print(f"  {p['id']}: {found['title']} | {found['credit']} | {found['license']}")
            if not args.write:
                continue
            ext = ".png" if found["thumb"].lower().endswith(".png") else ".jpg"
            fname = f"{p['id']}{ext}"
            img = client.get(found["thumb"])
            img.raise_for_status()
            photos_dir.mkdir(parents=True, exist_ok=True)
            (photos_dir / fname).write_bytes(img.content)
            text = add_photo(text, p["id"], {"file": fname, "credit": found["credit"], "license": found["license"],
                                             "source_url": found["page"], "checked_on": today})
            added += 1
    if args.write:
        args.yaml.write_text(text, encoding="utf-8")
        print(f"Added photos to {added} of {len(places)} places in {args.yaml}; files in {photos_dir}")
    else:
        print("Dry run. Check the matches above, then re-run with --write.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
