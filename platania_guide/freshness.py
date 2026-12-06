"""Opening-hours evaluation and staleness rules for dated catalog fields."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

from .catalog.models import OpeningHours, Price


@dataclass
class HoursStatus:
    state: Literal["open", "closed", "unknown"]
    opens: str | None = None
    closes: str | None = None
    checked_on: date | None = None
    source_id: str | None = None
    additional_periods: tuple[tuple[str, str], ...] = ()


def _in_season(day: date, start: str, end: str) -> bool:
    md = day.strftime("%m-%d")
    return start <= md <= end if start <= end else (md >= start or md <= end)


def is_stale(checked_on: date, today: date, max_age_days: int) -> bool:
    return today - checked_on > timedelta(days=max_age_days)


def hours_on(hours: list[OpeningHours], day: date, today: date, max_age_days: int) -> HoursStatus:
    """Most specific matching rule wins; stale or missing rules give 'unknown'."""
    weekday = str(day.weekday())
    matching = [h for h in hours if _in_season(day, h.season_start, h.season_end) and weekday in h.weekdays]
    fresh = [h for h in matching if not is_stale(h.checked_on, today, max_age_days)]
    if not fresh:
        return HoursStatus("unknown", checked_on=matching[0].checked_on if matching else None)
    # Prefer explicit closures, then the narrowest season.
    fresh.sort(key=lambda h: (not h.closed, _season_len(h)))
    h = fresh[0]
    if h.closed:
        return HoursStatus("closed", checked_on=h.checked_on, source_id=h.source_id)
    additional = tuple(sorted({
        (period.opens, period.closes) for period in fresh[1:]
        if period.opens and period.closes and period.opens != h.opens
        and (period.season_start, period.season_end, period.weekdays, period.source_id, period.checked_on)
        == (h.season_start, h.season_end, h.weekdays, h.source_id, h.checked_on)
    }))
    return HoursStatus("open", h.opens, h.closes, h.checked_on, h.source_id, additional)


def _season_len(h: OpeningHours) -> int:
    def doy(md: str) -> int:
        m, d = md.split("-")
        return date(2001, int(m), int(d)).timetuple().tm_yday
    s, e = doy(h.season_start), doy(h.season_end)
    return e - s if e >= s else 365 - s + e


def price_usable(p: Price, day: date, today: date, max_age_days: int) -> bool:
    """A price may feed an estimate only if it is real, in effect on `day`, and not stale."""
    if p.is_sample:
        return False
    if p.valid_from and day < p.valid_from:
        return False
    if p.valid_to and day > p.valid_to:
        return False
    return not is_stale(p.checked_on, today, max_age_days)
