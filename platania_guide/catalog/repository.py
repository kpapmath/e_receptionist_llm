"""Read-only catalog access. Handlers depend on the `Catalog` protocol, not on SQLite."""

from __future__ import annotations

import json
import sqlite3
import threading
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Protocol

from ..text import search_key
from .db import LATEST_VERSION, connect_ro
from .establishments import EstablishmentProfile
from .food import link_food
from .review_analytics import ReviewInsight
from .models import (Connection, Event, MenuItem, Notice, OpeningHours, Photo, Place, PlaceRoute, Price, Rating,
                     Source, Timetable)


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
    def connections(self) -> list[Connection]: ...
    def events(self) -> list[Event]: ...
    def snapshot_date(self) -> str | None: ...
    def route(self, origin_id: str, place_id: str, mode: str) -> PlaceRoute | None: ...


class SqliteCatalog:
    def __init__(self, path: Path):
        self.path = path
        self._conn = connect_ro(path)
        self._lock = threading.Lock()
        version = self._conn.execute("PRAGMA user_version").fetchone()[0]
        if version not in (13, 14, 15, 16, LATEST_VERSION):
            raise RuntimeError(f"Catalog schema v{version}, app expects v{LATEST_VERSION}. Rebuild the catalog.")
        self._places = self._load_places()
        if version >= 14:
            self._load_beach_profiles()
        if version >= 15:
            self._load_establishments()
        self._alias_keys = self._load_aliases()
        self._connections = self._load_connections()
        self._events = [Event.model_validate(dict(r)) for r in self._rows("SELECT * FROM events ORDER BY start, id")]
        self._routes = {(r["origin_id"], r["place_id"], r["mode"]): PlaceRoute.model_validate(dict(r))
                        for r in self._rows("SELECT * FROM place_routes")} if version >= 16 else {}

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
        photos: dict[str, list[Photo]] = {}
        for r in self._rows("SELECT * FROM photos ORDER BY place_id, position"):
            d = dict(r)
            pid = d.pop("place_id")
            d.pop("position")
            photos.setdefault(pid, []).append(Photo.model_validate(d))
        menus: dict[str, list[MenuItem]] = {}
        for r in self._rows("SELECT * FROM menu_items ORDER BY place_id, position"):
            d = dict(r)
            pid = d.pop("place_id")
            d.pop("position")
            menus.setdefault(pid, []).append(MenuItem.model_validate(d))
        ratings: dict[str, list[Rating]] = {}
        for r in self._rows("SELECT * FROM place_ratings ORDER BY place_id, position"):
            d = dict(r)
            pid = d.pop("place_id")
            d.pop("position")
            ratings.setdefault(pid, []).append(Rating.model_validate(d))
        aliases: dict[str, list[str]] = {}
        for r in self._rows("SELECT place_id, alias FROM aliases"):
            aliases.setdefault(r["place_id"], []).append(r["alias"])
        places = {}
        for r in self._rows("SELECT * FROM places"):
            d = dict(r)
            d["aliases"] = aliases.get(d["id"], [])
            d["hours"] = hours.get(d["id"], [])
            d["prices"] = prices.get(d["id"], [])
            d["photos"] = photos.get(d["id"], [])
            d["ratings"] = ratings.get(d["id"], [])
            d["menu"] = menus.get(d["id"], [])
            d["rental_kinds"] = [k for k in (d.get("rental_kinds") or "").split(",") if k]
            d["food_nearby"] = [k for k in (d.get("food_nearby") or "").split(",") if k]
            places[d["id"]] = Place.model_validate(d)
        link_food(places)
        return places

    def _load_beach_profiles(self) -> None:
        from .beaches import BeachProfile, FacilityEvidence

        evidence = {}
        for row in self._rows("SELECT * FROM beach_evidence ORDER BY id"):
            evidence.setdefault((row["beach_id"], row["section_id"]), []).append(
                FacilityEvidence.model_validate({**json.loads(row["metadata"]), "attribute": row["attribute"],
                                                 "source_id": row["source_id"], "available": row["available"]}))
        sections = {}
        for row in self._rows("SELECT * FROM beach_sections ORDER BY id"):
            sections.setdefault(row["beach_id"], []).append(
                {**json.loads(row["metadata"]), "id": row["id"], "venue_id": row["venue_id"],
                 "evidence": evidence.get((row["beach_id"], row["id"]), [])})
        for row in self._rows("SELECT * FROM beach_profiles"):
            beach = self._places[row["beach_id"]]
            beach.beach_profile = BeachProfile.model_validate(
                {**json.loads(row["metadata"]), "evidence": evidence.get((beach.id, None), []),
                 "sections": sections.get(beach.id, [])})

    def _load_connections(self) -> list[Connection]:
        times: dict[str, list[Timetable]] = {}
        for r in self._rows("SELECT * FROM connection_times ORDER BY id"):
            d = dict(r)
            cid = d.pop("connection_id")
            d.pop("id")
            d["outbound"] = [x for x in d["outbound"].split(",") if x]
            d["inbound"] = [x for x in d["inbound"].split(",") if x]
            times.setdefault(cid, []).append(Timetable.model_validate(d))
        out = []
        for r in self._rows("SELECT * FROM connections ORDER BY id"):
            d = dict(r)
            d["timetables"] = times.get(d["id"], [])
            out.append(Connection.model_validate(d))
        return out

    def _load_establishments(self) -> None:
        profiles = {r["place_id"]: json.loads(r["metadata"])
                    for r in self._rows("SELECT * FROM establishment_profiles")}
        tables = [
            ("establishment_evidence", "facts", ("source_id", "attribute")),
            ("poi_external_ids", "external_ids", ("provider", "external_id", "source_id")),
            ("poi_relationships", "relationships", ("related_place_id", "kind", "source_id")),
        ]
        for table, field, keys in tables:
            for row in self._rows(f"SELECT * FROM {table} ORDER BY rowid"):
                item = {**json.loads(row["metadata"]), **{key: row[key] for key in keys}}
                if table == "poi_relationships":
                    item["place_id"] = item.pop("related_place_id")
                profiles[row["place_id"]].setdefault(field, []).append(item)
        for pid, profile in profiles.items():
            self._places[pid].establishment = EstablishmentProfile.model_validate(profile)
        for row in self._rows("SELECT * FROM review_insights"):
            self._places[row["place_id"]].review_insight = ReviewInsight.model_validate_json(row["aggregate"])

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

    def connections(self) -> list[Connection]:
        return list(self._connections)

    def events(self) -> list[Event]:
        return list(self._events)

    def snapshot_date(self) -> str | None:
        rows = self._rows("SELECT value FROM meta WHERE key = 'snapshot_date'")
        return rows[0]["value"] if rows else None

    def route(self, origin_id: str, place_id: str, mode: str) -> PlaceRoute | None:
        """The precomputed journey from an origin to a place for one way of travelling, if any."""
        return self._routes.get((origin_id, place_id, mode))
