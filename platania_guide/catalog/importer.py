"""Build a versioned SQLite snapshot from a reviewed YAML catalog file.

The new snapshot is written next to the live one, validated, and only then
swapped in. The previous snapshot is kept as `<name>.prev.sqlite` for rollback.
"""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import yaml

from ..geo import geodesic_distance_m, within_radius
from ..text import search_key
from .db import connect_rw, migrate
from .models import CatalogFile


@dataclass
class ImportReport:
    places: int = 0
    prices: int = 0
    notices: int = 0
    connections: int = 0
    events: int = 0
    outside_radius: list[str] = field(default_factory=list)
    unverified: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


class ImportErrorList(ValueError):
    pass


def load_catalog_file(path: Path) -> CatalogFile:
    with open(path, encoding="utf-8") as fh:
        return CatalogFile.model_validate(yaml.safe_load(fh))


def validate(cat: CatalogFile, center: tuple[float, float], radius_m: float,
             photos_dir: Path | None = None) -> ImportReport:
    errors: list[str] = []
    report = ImportReport()
    source_ids = {s.id for s in cat.sources}
    place_ids: set[str] = set()
    for p in cat.places:
        if p.id in place_ids:
            errors.append(f"duplicate place id {p.id}")
        place_ids.add(p.id)
        if p.source_id and p.source_id not in source_ids:
            errors.append(f"{p.id}: unknown source {p.source_id}")
        for h in p.hours:
            if h.source_id not in source_ids:
                errors.append(f"{p.id}: hours reference unknown source {h.source_id}")
        for pr in p.prices:
            if pr.source_id not in source_ids:
                errors.append(f"{p.id}: price reference unknown source {pr.source_id}")
            if pr.is_sample:
                report.warnings.append(f"{p.id}: sample price '{pr.item_en}' will not be used for estimates")
            if pr.valid_to is None and pr.valid_from is None:
                report.warnings.append(f"{p.id}: undated price '{pr.item_en}'")
        if p.category not in ("campsite", "airport"):  # airports are answered as travel hubs at any distance
            d = geodesic_distance_m(center[0], center[1], p.lat, p.lon)
            if not within_radius(d, radius_m):
                report.outside_radius.append(f"{p.id} ({d / 1000:.1f} km)")
        if p.review_status != "reviewed":
            report.unverified.append(p.id)
        for ph in p.photos:
            if photos_dir is not None and not (photos_dir / ph.file).is_file():
                report.warnings.append(f"{p.id}: photo {ph.file} not found in {photos_dir}; it will not be shown")
        if not (p.description_en and p.description_el):
            report.warnings.append(f"{p.id}: missing short description (description_en / description_el)")
        if p.category == "island" and not (p.getting_there_en and p.getting_there_el):
            report.warnings.append(f"{p.id}: island without getting_there_en / getting_there_el")
        if not p.aliases:
            report.warnings.append(f"{p.id}: no aliases; only the official names will match")
    connection_ids: set[str] = set()
    for c in cat.connections:
        if c.id in connection_ids:
            errors.append(f"duplicate connection id {c.id}")
        connection_ids.add(c.id)
        if c.source_id not in source_ids:
            errors.append(f"connection {c.id}: unknown source {c.source_id}")
        for end in (c.from_id, c.to_id):
            if end not in place_ids:
                errors.append(f"connection {c.id}: unknown place {end}")
        if c.review_status != "reviewed":
            report.unverified.append(f"connection:{c.id}")
    event_ids: set[str] = set()
    for e in cat.events:
        if e.id in event_ids:
            errors.append(f"duplicate event id {e.id}")
        event_ids.add(e.id)
        if e.source_id not in source_ids:
            errors.append(f"event {e.id}: unknown source {e.source_id}")
        if e.place_id not in place_ids:
            errors.append(f"event {e.id}: unknown place {e.place_id}")
        if e.review_status != "reviewed":
            report.unverified.append(f"event:{e.id}")
    for p in cat.places:
        if p.category == "rental" and not p.rental_kinds:
            report.warnings.append(f"{p.id}: rental without rental_kinds")
        if p.food_nearby and p.category != "beach":
            report.warnings.append(f"{p.id}: food_nearby is only used on beaches")
    for n in cat.notices:
        if n.source_id not in source_ids:
            errors.append(f"notice {n.id}: unknown source {n.source_id}")
        if n.place_id and n.place_id not in place_ids:
            errors.append(f"notice {n.id}: unknown place {n.place_id}")
    if errors:
        raise ImportErrorList("; ".join(errors))
    return report


def write_snapshot(cat: CatalogFile, out_path: Path) -> ImportReport:
    if out_path.exists():
        out_path.unlink()
    conn = connect_rw(out_path)
    report = ImportReport()
    try:
        migrate(conn)
        conn.execute("INSERT INTO meta VALUES ('snapshot_date', ?)", (cat.snapshot_date.isoformat(),))
        conn.execute("INSERT INTO meta VALUES ('built_on', ?)", (date.today().isoformat(),))
        for s in cat.sources:
            conn.execute(
                "INSERT INTO sources VALUES (?,?,?,?,?,?)",
                (s.id, s.url, s.title, s.kind, s.checked_on.isoformat(),
                 s.published_on.isoformat() if s.published_on else None),
            )
        for p in cat.places:
            conn.execute(
                "INSERT INTO places (id, category, name_el, name_en, lat, lon, access_lat, access_lon,"
                " access_kind, description_el, description_en, accessibility, seasonality, review_status,"
                " checked_on, source_id, google_rating, google_reviews, google_checked_on, getting_there_el,"
                " getting_there_en, rental_kinds, trail_km, trail_minutes, trail_ascent_m, trail_difficulty,"
                " trail_end_lat, trail_end_lon, trail_via_lat, trail_via_lon, trail_url, food_nearby)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (p.id, p.category, p.name_el, p.name_en, p.lat, p.lon, p.access_lat, p.access_lon,
                 p.access_kind, p.description_el, p.description_en, p.accessibility, p.seasonality,
                 p.review_status, p.checked_on.isoformat(), p.source_id, p.google_rating, p.google_reviews,
                 p.google_checked_on.isoformat() if p.google_checked_on else None,
                 p.getting_there_el, p.getting_there_en, ",".join(p.rental_kinds), p.trail_km, p.trail_minutes,
                 p.trail_ascent_m, p.trail_difficulty, p.trail_end_lat, p.trail_end_lon, p.trail_via_lat,
                 p.trail_via_lon, p.trail_url, ",".join(p.food_nearby)),
            )
            keys: dict[str, str] = {}
            for alias in [p.name_el, p.name_en, *p.aliases]:
                k = search_key(alias)
                if k and k not in keys:
                    keys[k] = alias
            for k, alias in keys.items():
                conn.execute("INSERT INTO aliases VALUES (?,?,?)", (p.id, alias, k))
            for h in p.hours:
                conn.execute(
                    "INSERT INTO opening_hours (place_id, season_start, season_end, weekdays, opens, closes,"
                    " closed, source_id, checked_on) VALUES (?,?,?,?,?,?,?,?,?)",
                    (p.id, h.season_start, h.season_end, h.weekdays, h.opens, h.closes, int(h.closed),
                     h.source_id, h.checked_on.isoformat()),
                )
            for pos, mi in enumerate(p.menu):
                conn.execute(
                    "INSERT INTO menu_items VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (p.id, pos, mi.section, mi.name_el, mi.name_en, mi.price_eur, mi.unit_el, mi.unit_en,
                     int(mi.from_reviews), mi.source_url, mi.checked_on.isoformat()),
                )
            for pos, rt in enumerate(p.ratings):
                conn.execute(
                    "INSERT INTO place_ratings VALUES (?,?,?,?,?,?,?,?)",
                    (p.id, pos, rt.source, rt.value, rt.scale, rt.count, rt.url, rt.checked_on.isoformat()),
                )
            for pos, ph in enumerate(p.photos):
                conn.execute(
                    "INSERT INTO photos (place_id, position, file, credit, license, source_url, checked_on)"
                    " VALUES (?,?,?,?,?,?,?)",
                    (p.id, pos, ph.file, ph.credit, ph.license, ph.source_url, ph.checked_on.isoformat()),
                )
            for pr in p.prices:
                conn.execute(
                    "INSERT INTO prices (place_id, kind, item_el, item_en, low_eur, high_eur, unit,"
                    " people_per_unit, shared, valid_from, valid_to, is_sample, source_id, checked_on)"
                    " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (p.id, pr.kind, pr.item_el, pr.item_en, pr.low_eur, pr.high_eur, pr.unit,
                     pr.people_per_unit, int(pr.shared),
                     pr.valid_from.isoformat() if pr.valid_from else None,
                     pr.valid_to.isoformat() if pr.valid_to else None,
                     int(pr.is_sample), pr.source_id, pr.checked_on.isoformat()),
                )
                report.prices += 1
            report.places += 1
        for n in cat.notices:
            conn.execute(
                "INSERT INTO notices VALUES (?,?,?,?,?,?,?,?,?,?)",
                (n.id, n.place_id, n.kind, ",".join(n.modes), n.title_el, n.title_en,
                 n.valid_from.isoformat(), n.valid_to.isoformat() if n.valid_to else None,
                 n.source_id, n.checked_on.isoformat()),
            )
            report.notices += 1
        for c in cat.connections:
            conn.execute(
                "INSERT INTO connections VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (c.id, c.mode, c.operator, c.from_id, c.to_id, c.duration_min, c.duration_max, c.summary_el,
                 c.summary_en, c.phone, c.review_status, c.source_id, c.checked_on.isoformat()),
            )
            for tt in c.timetables:
                conn.execute(
                    "INSERT INTO connection_times (connection_id, valid_from, valid_to, weekdays, outbound, inbound)"
                    " VALUES (?,?,?,?,?,?)",
                    (c.id, tt.valid_from.isoformat(), tt.valid_to.isoformat(), tt.weekdays, ",".join(tt.outbound),
                     ",".join(tt.inbound)),
                )
            report.connections += 1
        for e in cat.events:
            conn.execute(
                "INSERT INTO events VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (e.id, e.kind, e.name_el, e.name_en, e.place_id, e.start.isoformat(),
                 e.end.isoformat() if e.end else None, int(e.annual), int(e.date_confirmed), e.when_el, e.when_en,
                 e.description_el, e.description_en, e.review_status, e.source_id, e.checked_on.isoformat()),
            )
            report.events += 1
        conn.commit()
        if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ImportErrorList("integrity check failed")
        if conn.execute("PRAGMA foreign_key_check").fetchall():
            raise ImportErrorList("foreign key check failed")
    finally:
        conn.close()
    return report


def build_catalog(
    yaml_path: Path,
    live_path: Path,
    center: tuple[float, float],
    radius_m: float,
    allow_unverified: bool = False,
    photos_dir: Path | None = None,
) -> ImportReport:
    cat = load_catalog_file(yaml_path)
    report = validate(cat, center, radius_m, photos_dir)
    if report.unverified and not allow_unverified:
        raise ImportErrorList(
            f"{len(report.unverified)} unverified places (e.g. {report.unverified[0]}). "
            "Review them or pass --allow-unverified for a development snapshot."
        )
    live_path.parent.mkdir(parents=True, exist_ok=True)
    staging = live_path.with_suffix(".staging.sqlite")
    written = write_snapshot(cat, staging)
    # Smoke-test the staged snapshot with the runtime reader before switching.
    from .repository import SqliteCatalog

    SqliteCatalog(staging)
    if live_path.exists():
        shutil.copy2(live_path, live_path.with_suffix(".prev.sqlite"))
    os.replace(staging, live_path)
    report.places, report.prices, report.notices = written.places, written.prices, written.notices
    report.connections, report.events = written.connections, written.events
    return report


def rollback(live_path: Path) -> None:
    prev = live_path.with_suffix(".prev.sqlite")
    if not prev.exists():
        raise FileNotFoundError(f"No previous snapshot at {prev}")
    os.replace(prev, live_path)
