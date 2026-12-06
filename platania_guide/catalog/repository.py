"""Read-only catalog access. Handlers depend on the `Catalog` protocol, not on SQLite."""

from __future__ import annotations

import sqlite3
import threading
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Protocol

from ..text import search_key
from .db import LATEST_VERSION, connect_ro
from .models import Notice, OpeningHours, Place, Price, Source


@dataclass(frozen=True)
class NameMatch:
    place: Place
    alias: str
    score: int  # length of the matched key; longer = more specific


class Catalog(Protocol):
    def get(self, place_id: str) -> Place | None: ...
    def all_places(self) -> list[Place]: ...
    def by_category(self, category: str) -> list[Place]: ...
    def find_by_name(self, text: str) -> list[NameMatch]: ...
    def notices_for(self, place_id: str, day: date) -> list[Notice]: ...
    def source(self, source_id: str) -> Source | None: ...
    def snapshot_date(self) -> str | None: ...


class SqliteCatalog:
    def __init__(self, path: Path):
        self.path = path
        self._conn = connect_ro(path)
        self._lock = threading.Lock()
        version = self._conn.execute("PRAGMA user_version").fetchone()[0]
        if version != LATEST_VERSION:
            raise RuntimeError(f"Catalog schema v{version}, app expects v{LATEST_VERSION}. Rebuild the catalog.")
        self._places = self._load_places()
        self._alias_keys = self._load_aliases()

    # -- loading -----------------------------------------------------------
    def _rows(self, sql: str, args: tuple = ()) -> list[sqlite3.Row]:
        with self._lock:
            return self._conn.execute(sql, args).fetchall()

    def _load_places(self) -> dict[str, Place]:
        hours: dict[str, list[OpeningHours]] = {}
        for r in self._rows("SELECT * FROM opening_hours ORDER BY id"):
            d = dict(r)
            pid = d.pop("place_id")
            d.pop("id")
            hours.setdefault(pid, []).append(OpeningHours.model_validate(d))
        prices: dict[str, list[Price]] = {}
        for r in self._rows("SELECT * FROM prices ORDER BY id"):
            d = dict(r)
            pid = d.pop("place_id")
            d.pop("id")
            prices.setdefault(pid, []).append(Price.model_validate(d))
        aliases: dict[str, list[str]] = {}
        for r in self._rows("SELECT place_id, alias FROM aliases"):
            aliases.setdefault(r["place_id"], []).append(r["alias"])
        places = {}
        for r in self._rows("SELECT * FROM places"):
            d = dict(r)
            d["aliases"] = aliases.get(d["id"], [])
            d["hours"] = hours.get(d["id"], [])
            d["prices"] = prices.get(d["id"], [])
            places[d["id"]] = Place.model_validate(d)
        return places

    def _load_aliases(self) -> list[tuple[str, str, str]]:
        return [(r["key"], r["place_id"], r["alias"]) for r in self._rows("SELECT key, place_id, alias FROM aliases")]

    # -- protocol ----------------------------------------------------------
    def get(self, place_id: str) -> Place | None:
        return self._places.get(place_id)

    def all_places(self) -> list[Place]:
        return list(self._places.values())

    def by_category(self, category: str) -> list[Place]:
        return [p for p in self._places.values() if p.category == category]

    def find_by_name(self, text: str) -> list[NameMatch]:
        """Return places whose alias appears as whole words in `text`, most specific first.

        Only the best-scoring match per place is kept. If several places tie on the
        best score, the caller must ask the visitor which one they mean.
        """
        query = f" {search_key(text)} "
        best: dict[str, NameMatch] = {}
        for key, pid, alias in self._alias_keys:
            if key and f" {key} " in query:
                m = NameMatch(self._places[pid], alias, len(key))
                if pid not in best or m.score > best[pid].score:
                    best[pid] = m
        matches = sorted(best.values(), key=lambda m: -m.score)
        if not matches:
            return []
        # Drop matches whose alias is contained in a longer matched alias
        # ("milina" inside "milina beach").
        kept: list[NameMatch] = []
        for m in matches:
            mk = search_key(m.alias)
            if any(f" {mk} " in f" {search_key(k.alias)} " and k.score > m.score for k in kept):
                continue
            kept.append(m)
        return kept

    def notices_for(self, place_id: str, day: date) -> list[Notice]:
        rows = self._rows(
            "SELECT * FROM notices WHERE place_id = ? AND valid_from <= ? AND (valid_to IS NULL OR valid_to >= ?)",
            (place_id, day.isoformat(), day.isoformat()),
        )
        out = []
        for r in rows:
            d = dict(r)
            d["modes"] = [m for m in d["modes"].split(",") if m]
            out.append(Notice.model_validate(d))
        return out

    def source(self, source_id: str) -> Source | None:
        rows = self._rows("SELECT * FROM sources WHERE id = ?", (source_id,))
        return Source.model_validate(dict(rows[0])) if rows else None

    def snapshot_date(self) -> str | None:
        rows = self._rows("SELECT value FROM meta WHERE key = 'snapshot_date'")
        return rows[0]["value"] if rows else None
