#!/usr/bin/env python3
"""Find openly licensed photos for catalog places on Openverse (Flickr, Wikimedia and others).

Openverse (https://openverse.org) indexes Creative Commons and public-domain images.
For each place in the chosen categories it searches "<name> Pelion" (islands: the name
alone) and keeps only CC0, public-domain, CC BY and CC BY-SA images whose title names
the place and does not name another region. The image is saved in the photos directory
with its author, licence and source page.

    python scripts/openverse_photos.py                    # dry run: print the photo picked per place
    python scripts/openverse_photos.py --write            # download and add `photos:` to the YAML
    python scripts/openverse_photos.py --only milina --skip mourtias-beach --write

Places that already have photos are skipped. Look at every photo before release.
Then rebuild the catalog with scripts/build_catalog.py.
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

import httpx
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from commons_photos import add_photo, fold, tokens  # noqa: E402
from platania_guide.config import get_settings  # noqa: E402

API = "https://api.openverse.org/v1/images/"
HEADERS = {"User-Agent": "PlataniaLocalGuide/1.0 (offline tourist guide photo fetcher)"}
CATEGORIES = ("beach", "village", "island", "attraction")
LICENSES = {"by": "CC BY", "by-sa": "CC BY-SA", "cc0": "CC0", "pdm": "Public domain"}
# Same names elsewhere in Greece: never take a photo whose title mentions these.
OFF_TOPIC = re.compile(r"\b(banner|beehives?|memorial|propan|map|logo|sign|insect|flower|plant)\b", re.I)
MAX_WIDTH = 1200        # photos are shrunk to this width with ffmpeg (offline kiosk: keep files small)
MAX_ASPECT = 2.0  # wider than 2:1 (Wikivoyage banners, panoramas) crops badly in the photo cards
OTHER_REGIONS = re.compile(r"\b(samos|crete|kriti|chania|creta|kreta|naxos|corfu|rhodes|lesvos|kos)\b", re.I)


def search(client: httpx.Client, query: str) -> list[dict]:
    r = client.get(API, params={"q": query, "license": ",".join(LICENSES), "page_size": 20, "mature": "false"})
    r.raise_for_status()
    return r.json().get("results", [])


def pick(results: list[dict], place: dict) -> dict | None:
    names = tokens(place)
    best, best_score = None, -1
    for r in results:
        title = r.get("title") or ""
        text = fold(" ".join([title, " ".join(t.get("name", "") for t in r.get("tags") or [])]))
        if not any(n in fold(title) for n in names) or OTHER_REGIONS.search(text):
            continue
        w, h = r.get("width") or 0, r.get("height") or 1
        if w < 800 or w / h > MAX_ASPECT or OFF_TOPIC.search(title):
            continue
        if r.get("license") not in LICENSES or not r.get("url"):
            continue
        if (r.get("filetype") or "jpg").lower() not in ("jpg", "jpeg", "png", "webp"):
            continue
        score = (1 if "pelion" in text or "πηλιο" in text or place["category"] == "island" else 0)
        score += 1 if (r.get("width") or 0) >= (r.get("height") or 1) else 0
        if score > best_score:
            lic = f"{LICENSES[r['license']]} {r.get('license_version') or ''}".strip()
            # Wikimedia rate-limits full-size originals and asks tools to use thumbnails instead.
            url = r.get("thumbnail") if r.get("source") == "wikimedia" and r.get("thumbnail") else r["url"]
            best, best_score = {"title": title, "url": url, "page": r.get("foreign_landing_url"),
                                "credit": (r.get("creator") or "Unknown author")[:120], "license": lic,
                                "provider": r.get("source")}, score
    return best


def shrink(path: Path) -> None:
    """Scale a photo down to MAX_WIDTH with ffmpeg, if it is wider and ffmpeg is installed."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg or path.stat().st_size < 350_000:
        return
    tmp = path.with_suffix(".tmp" + path.suffix)
    done = subprocess.run([ffmpeg, "-v", "error", "-y", "-i", str(path), "-vf", f"scale='min({MAX_WIDTH},iw)':-2",
                           "-q:v", "4", str(tmp)], capture_output=True, timeout=60)
    if done.returncode == 0 and tmp.exists() and tmp.stat().st_size > 0:
        tmp.replace(path)
    else:
        tmp.unlink(missing_ok=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("yaml", nargs="?", type=Path, default=Path("data/seed/places.yaml"))
    ap.add_argument("--write", action="store_true", help="download photos and update the YAML (default: dry run)")
    ap.add_argument("--only", action="append", default=[], help="place id to process (repeatable)")
    ap.add_argument("--skip", action="append", default=[], help="place id to leave out (repeatable)")
    ap.add_argument("--shrink-existing", action="store_true", help="only shrink photos already in the folder")
    args = ap.parse_args()

    s = get_settings()
    photos_dir = s.resolve_path(s.catalog.photos_dir)
    text = args.yaml.read_text(encoding="utf-8")
    if args.shrink_existing:
        for f in sorted(photos_dir.glob("*.jp*g")):
            shrink(f)
        print("Shrunk existing photos where needed.")
        return 0
    places = [p for p in yaml.safe_load(text)["places"]
              if p["category"] in CATEGORIES and not p.get("photos")
              and (not args.only or p["id"] in args.only) and p["id"] not in args.skip]
    today = date.today().isoformat()
    added = 0
    with httpx.Client(timeout=30, headers=HEADERS, follow_redirects=True) as client:
        for p in places:
            name = p["name_en"].split(" (")[0]
            query = name if p["category"] == "island" else f"{name} Pelion"
            try:
                found = pick(search(client, query), p)
            except httpx.HTTPError as exc:
                print(f"  {p['id']}: Openverse request failed ({exc})", file=sys.stderr)
                continue
            if not found:
                print(f"  {p['id']}: no matching openly licensed photo")
                continue
            print(f"  {p['id']}: {found['title']} | {found['credit']} | {found['license']} | {found['page']}")
            if not args.write:
                continue
            ext = ".png" if found["url"].lower().endswith(".png") else ".jpg"
            fname = f"{p['id']}{ext}"
            try:
                img = client.get(found["url"])
                img.raise_for_status()
            except httpx.HTTPError as exc:
                print(f"  {p['id']}: download failed ({exc})", file=sys.stderr)
                continue
            if not img.headers.get("content-type", "").startswith("image/"):
                print(f"  {p['id']}: not an image ({img.headers.get('content-type')})", file=sys.stderr)
                continue
            photos_dir.mkdir(parents=True, exist_ok=True)
            (photos_dir / fname).write_bytes(img.content)
            shrink(photos_dir / fname)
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
