#!/usr/bin/env python3
"""Generate a private, aggregate-only JSON export from consented first-party JSONL."""

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from platania_guide.catalog.review_analytics import LocalReviewExport, analyze  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path, help="new aggregate JSON path; keep outside version control")
    args = parser.parse_args()
    try:
        results = analyze(LocalReviewExport(args.input), date.today())
        fd = os.open(args.output, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as output:
            json.dump([row.model_dump(mode="json") for row in results], output, ensure_ascii=False, indent=2)
    except (OSError, ValueError):
        # Validation errors can contain private text. Keep details out of console and logs.
        print("Review input or output could not be processed.", file=sys.stderr)
        return 1
    print(f"Wrote {len(results)} aggregate records.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
