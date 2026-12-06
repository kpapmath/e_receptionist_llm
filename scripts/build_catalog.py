#!/usr/bin/env python3
"""Validate a YAML catalog and publish it as the live SQLite snapshot.

    python scripts/build_catalog.py data/seed/places.yaml --allow-unverified
    python scripts/build_catalog.py --rollback
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from platania_guide.catalog.importer import ImportErrorList, build_catalog, rollback  # noqa: E402
from platania_guide.config import get_settings  # noqa: E402


def main() -> int:
    s = get_settings()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("yaml", nargs="?", type=Path, help="reviewed catalog YAML")
    ap.add_argument("--out", type=Path, default=s.resolve_path(s.catalog.path))
    ap.add_argument("--allow-unverified", action="store_true", help="allow unreviewed places (development only)")
    ap.add_argument("--rollback", action="store_true", help="restore the previous snapshot")
    ap.add_argument("--review-insights", type=Path, help="approved aggregate-only first-party review JSON")
    ap.add_argument("--omit-ratings", action="store_true",
                    help="leave review-site ratings and review-named dishes out of the snapshot")
    args = ap.parse_args()

    if args.rollback:
        rollback(args.out)
        print(f"Restored previous snapshot to {args.out}")
        return 0
    if not args.yaml:
        ap.error("a YAML file is required unless --rollback is given")
    try:
        report = build_catalog(args.yaml, args.out, (s.region.center.lat, s.region.center.lon), s.radius_m,
                               allow_unverified=args.allow_unverified,
                               photos_dir=s.resolve_path(s.catalog.photos_dir),
                               review_insights_path=args.review_insights,
                               include_ratings=not args.omit_ratings)
    except (ImportErrorList, OSError) as exc:
        print(f"Import rejected: {exc}", file=sys.stderr)
        return 1
    print(f"Published {args.out}: {report.places} places, {report.prices} prices, {report.notices} notices, "
          f"{report.connections} connections, {report.events} events")
    if report.outside_radius:
        print(f"  outside {s.region.radius_km:g} km (kept, never recommended): {', '.join(report.outside_radius)}")
    if report.unverified:
        print(f"  UNVERIFIED ({len(report.unverified)}): {', '.join(report.unverified)}")
    for w in report.warnings:
        print(f"  warning: {w}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
