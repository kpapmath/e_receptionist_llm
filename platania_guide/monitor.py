"""Monitoring logs: every step of a request, kept in memory for the admin panel and in a rotating file.

Each guest request gets a short request id (`rid`), attached to every log line written while it
is handled, so the admin log view can follow one question from extraction to reply.
"""

from __future__ import annotations

import logging
import secrets
import threading
from collections import deque
from contextvars import ContextVar
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path

REQUEST_ID: ContextVar[str] = ContextVar("request_id", default="-")
FORMAT = "%(asctime)s %(levelname)s [%(rid)s] %(name)s: %(message)s"


def new_request_id() -> str:
    rid = secrets.token_hex(3)
    REQUEST_ID.set(rid)
    return rid


class RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if not hasattr(record, "rid"):
            record.rid = REQUEST_ID.get()
        return True


class RingBufferHandler(logging.Handler):
    """Keeps the last `capacity` records; each gets an increasing sequence number for polling."""

    def __init__(self, capacity: int = 2000):
        super().__init__(level=logging.INFO)
        self.records: deque[dict] = deque(maxlen=capacity)
        self.seq = 0
        self._lock = threading.Lock()
        self.addFilter(RequestIdFilter())

    def emit(self, record: logging.LogRecord) -> None:
        try:
            message = record.getMessage()
            if record.exc_info:
                message += "\n" + logging.Formatter().formatException(record.exc_info)
        except Exception:  # noqa: BLE001 - a broken log call must not break the guide
            message = str(record.msg)
        with self._lock:
            self.seq += 1
            self.records.append({
                "seq": self.seq,
                "time": datetime.fromtimestamp(record.created).isoformat(timespec="milliseconds"),
                "level": record.levelname,
                "logger": record.name,
                "rid": getattr(record, "rid", "-"),
                "message": message[:4000],
            })

    def since(self, seq: int = 0, level: str | None = None, limit: int = 500) -> list[dict]:
        order = {"DEBUG": 10, "INFO": 20, "WARNING": 30, "ERROR": 40, "CRITICAL": 50}
        floor = order.get((level or "").upper(), 0)
        with self._lock:
            items = [r for r in self.records if r["seq"] > seq and order.get(r["level"], 0) >= floor]
        return items[-limit:]


_HANDLER: RingBufferHandler | None = None


def install(capacity: int = 2000, file_path: Path | None = None) -> RingBufferHandler:
    """Attach the in-memory buffer (and a rotating file) to the root logger, once per process."""
    global _HANDLER
    root = logging.getLogger()
    if _HANDLER is None:
        _HANDLER = RingBufferHandler(capacity)
        root.addHandler(_HANDLER)
        if file_path is not None:
            file_path.parent.mkdir(parents=True, exist_ok=True)
            fh = RotatingFileHandler(file_path, maxBytes=1_000_000, backupCount=5, encoding="utf-8")
            fh.setLevel(logging.INFO)
            fh.addFilter(RequestIdFilter())
            fh.setFormatter(logging.Formatter(FORMAT))
            root.addHandler(fh)
        if root.level > logging.INFO or root.level == logging.NOTSET:
            root.setLevel(logging.INFO)
        for noisy in ("httpx", "httpcore", "uvicorn.access"):
            logging.getLogger(noisy).setLevel(logging.WARNING)
    return _HANDLER


def handler() -> RingBufferHandler | None:
    return _HANDLER
