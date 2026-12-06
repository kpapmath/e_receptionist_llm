"""Routing engine interface and the local Valhalla adapter."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Literal, Protocol

import httpx

from .config import Settings

log = logging.getLogger(__name__)

Mode = Literal["driving", "walking"]
_COSTING = {"driving": "auto", "walking": "pedestrian"}


@dataclass
class RouteResult:
    mode: Mode
    distance_km: float
    duration_min: float
    steps: list[str] = field(default_factory=list)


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

    def route(self, origin, dest, mode, locale) -> RouteResult:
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
            return RouteResult(mode, float(summary["length"]), float(summary["time"]) / 60.0, steps)
        except (KeyError, TypeError, ValueError) as exc:
            raise RouteUnavailable("unexpected valhalla response") from exc


def build_router(settings: Settings) -> Router:
    return ValhallaRouter(settings) if settings.routing.backend == "valhalla" else NullRouter()
