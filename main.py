"""Start the Camping Louisa local guide: python main.py"""

from __future__ import annotations

import argparse
import logging
import sys

import uvicorn

from platania_guide.config import get_settings


def main() -> int:
    settings = get_settings()
    parser = argparse.ArgumentParser(description="Camping Louisa local guide")
    parser.add_argument("--host", default=settings.server.host)
    parser.add_argument("--port", type=int, default=settings.server.port)
    parser.add_argument("--reload", action="store_true", help="development auto-reload")
    args = parser.parse_args()
    if args.host not in ("127.0.0.1", "localhost", "::1"):
        print("Refusing to bind to a non-loopback address in the first release.", file=sys.stderr)
        return 2
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    uvicorn.run("platania_guide.app:create_app", factory=True, host=args.host, port=args.port,
                reload=args.reload, access_log=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
