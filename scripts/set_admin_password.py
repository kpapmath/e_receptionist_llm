#!/usr/bin/env python3
"""Set (or change) the guide's admin password. Only a salted hash is stored.

    python scripts/set_admin_password.py

The guide picks up the new password straight away; existing admin sessions end.
"""

from __future__ import annotations

import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from platania_guide.admin import AdminStore  # noqa: E402
from platania_guide.config import get_settings  # noqa: E402

MIN_LENGTH = 8


def main() -> int:
    s = get_settings()
    store = AdminStore(s.resolve_path(s.admin.path))
    first = getpass.getpass("New admin password: ")
    if len(first) < MIN_LENGTH:
        print(f"Use at least {MIN_LENGTH} characters.", file=sys.stderr)
        return 1
    if getpass.getpass("Repeat it: ") != first:
        print("The passwords do not match.", file=sys.stderr)
        return 1
    store.set_password(first)
    print(f"Admin password saved (hashed) in {store.path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
