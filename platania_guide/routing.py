"""Routing engine interface and the local Valhalla adapter."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Literal, Protocol

import httpx

from .config import Settings

log = logging.getLogger(__name__)

Mode = Literal["driving", "walking", "bicycle", "motorbike"]
_COSTING = {"driving": "auto", "walking": "pedestrian", "bicycle": "bicycle", "motorbike": "motorcycle"}
ELEVATION_INTERVAL_M = 30.0   # height sample spacing along a route
SMOOTH_SAMPLES = 5            # moving average over ~150 m: 30 m terrain data is noisy beside roads
SLOPE_WINDOW_M = 150.0        # steepest slope is measured over this distance
_NO_DATA = -500.0             # Valhalla's height without terrain tiles


@dataclass
class RouteResult:
    mode: Mode
    distance_km: float
    duration_min: float
    steps: list[str] = field(default_factory=list)
    ascent_m: float | None = None       # total climb, from terrain data along the route
    descent_m: float | None = None
    max_slope_pct: float | None = None  # steepest uphill or downhill stretch


def elevation_stats(heights: list[float], interval_m: float = ELEVATION_INTERVAL_M
                    ) -> tuple[float, float, float] | None:
    """(climb m, descent m, steepest slope %) from heights sampled every interval_m; None without terrain data.

    Heights are smoothed first, so terrain-data noise neither inflates the climb nor fakes steep stretches."""
    hs = [h for h in heights if h is not None]
    if len(hs) < 2 or any(h <= _NO_DATA for h in hs):
        return None
    k = min(SMOOTH_SAMPLES, len(hs))
    half = k // 2
    hs = [sum(hs[max(0, i - half):i + half + 1]) / len(hs[max(0, i - half):i + half + 1]) for i in range(len(hs))]
    up = sum(max(0.0, b - a) for a, b in zip(hs, hs[1:]))
    down = sum(max(0.0, a - b) for a, b in zip(hs, hs[1:]))
    step = max(1, round(SLOPE_WINDOW_M / interval_m))
    slopes = [abs(hs[i + step] - hs[i]) / (step * interval_m) * 100 for i in range(len(hs) - step)]
    return round(up), round(down), round(max(slopes), 1) if slopes else 0.0


class RouteUnavailable(RuntimeError):
    """No verified route: engine down, timeout, or no path for this mode."""


class Router(Protocol):
    name: str

    def route(self, origin: tuple[float, float], dest: tuple[float, float], mode: Mode, locale: str) -> RouteResult: ...
    def available(self) -> bool: ...


class NullRouter:
    name = "none"

    def available(self) -> bool:
        return False

    def route(self, origin, dest, mode, locale) -> RouteResult:
        raise RouteUnavailable("routing disabled")


class ValhallaRouter:
    name = "valhalla"

    def __init__(self, settings: Settings, client: httpx.Client | None = None):
        self.client = client or httpx.Client(base_url=settings.routing.base_url, timeout=settings.routing.timeout_s)

    def available(self) -> bool:
        try:
            return self.client.get("/status", timeout=2).status_code == 200
        except httpx.HTTPError:
            return False

    def route(self, origin, dest, mode, locale, elevation: bool = False) -> RouteResult:
        """A route; with `elevation`, also the climb, descent and steepest slope from the terrain tiles."""
        body = {
            "locations": [{"lat": origin[0], "lon": origin[1]}, {"lat": dest[0], "lon": dest[1]}],
            "costing": _COSTING[mode],
            "units": "kilometers",
            "language": locale,
            "directions_options": {"units": "kilometers", "language": locale},
        }
        try:
            resp = self.client.post("/route", json=body)
        except httpx.HTTPError as exc:
            raise RouteUnavailable(f"valhalla unreachable: {type(exc).__name__}") from exc
        if resp.status_code != 200:
            raise RouteUnavailable(f"valhalla status {resp.status_code}")
        try:
            trip = resp.json()["trip"]
            summary = trip["summary"]
            steps = [m["instruction"] for leg in trip["legs"] for m in leg.get("maneuvers", []) if m.get("instruction")]
            result = RouteResult(mode, float(summary["length"]), float(summary["time"]) / 60.0, steps)
            shapes = [leg["shape"] for leg in trip["legs"] if leg.get("shape")]
        except (KeyError, TypeError, ValueError) as exc:
            raise RouteUnavailable("unexpected valhalla response") from exc
        if elevation:
            stats = self._elevation(shapes)
            if stats:
                result.ascent_m, result.descent_m, result.max_slope_pct = stats
        return result

    def _elevation(self, shapes: list[str]) -> tuple[float, float, float] | None:
        """Heights every ELEVATION_INTERVAL_M along the route shape, read from the terrain tiles.

        The road graph was built without terrain data, so the route's own elevation is empty;
        the height service reads the SRTM tiles directly."""
        heights: list[float] = []
        try:
            for shape in shapes:
                resp = self.client.post("/height", json={"encoded_polyline": shape, "shape_format": "polyline6",
                                                         "resample_distance": ELEVATION_INTERVAL_M})
                resp.raise_for_status()
                heights += [_NO_DATA if h is None else float(h) for h in resp.json()["height"]]
        except (httpx.HTTPError, KeyError, TypeError, ValueError):
            return None
        return elevation_stats(heights)


    def heights(self, points: list[tuple[float, float]]) -> list[float | None]:
        """Terrain heights (m) at points; None where there is no terrain data."""
        try:
            resp = self.client.post("/height", json={"shape": [{"lat": a, "lon": b} for a, b in points]})
            resp.raise_for_status()
            return [None if h is None or h <= _NO_DATA else float(h) for h in resp.json()["height"]]
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
            raise RouteUnavailable("valhalla heights unavailable") from exc


def build_router(settings: Settings) -> Router:
    return ValhallaRouter(settings) if settings.routing.backend == "valhalla" else NullRouter()
