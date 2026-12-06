"""Per-person cost estimates from itemized price ranges.

per-person = sum(individual items) + sum(shared items) / party size
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .catalog.models import Price

# Default items when the visitor asks "how much" without naming items.
DEFAULT_ITEMS = {
    "restaurant": ["food", "drink"],
    "cafe": ["drink"],
    "bar": ["drink"],
    "beach": ["beach_equipment", "parking"],
    "attraction": ["admission", "parking"],
    "village": ["parking"],
    "trail": ["parking"],
}


@dataclass
class CostLineItem:
    price: Price
    quantity: int           # units bought for the whole group
    shared: bool
    group_low: float        # total for the group
    group_high: float


@dataclass
class Estimate:
    party_size: int
    per_person_low: int
    per_person_high: int
    lines: list[CostLineItem] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)  # requested item kinds with no usable price

    @property
    def partial(self) -> bool:
        return bool(self.missing)


def is_shared(p: Price) -> bool:
    return p.shared or p.unit in ("per_vehicle", "per_group", "per_set")


def needs_party_size(prices: list[Price]) -> bool:
    return any(is_shared(p) for p in prices)


def estimate(requested_kinds: list[str], usable: list[Price], party_size: int) -> Estimate:
    """Build an estimate. `usable` must already be filtered for date, freshness and samples.

    For each requested kind, the first usable price of that kind is used.
    """
    if party_size < 1:
        raise ValueError("party_size must be >= 1")
    lines: list[CostLineItem] = []
    missing: list[str] = []
    low = high = 0.0
    for kind in requested_kinds:
        price = next((p for p in usable if p.kind == kind), None)
        if price is None:
            missing.append(kind)
            continue
        shared = is_shared(price)
        if shared:
            qty = math.ceil(party_size / price.people_per_unit) if price.unit == "per_set" else 1
            g_low, g_high = price.low_eur * qty, price.high_eur * qty
            low += g_low / party_size
            high += g_high / party_size
        else:
            qty = party_size
            g_low, g_high = price.low_eur * qty, price.high_eur * qty
            low += price.low_eur
            high += price.high_eur
        lines.append(CostLineItem(price, qty, shared, g_low, g_high))
    # Round outward to whole euros; tolerate float noise (21.0000001 -> 21).
    return Estimate(party_size, math.floor(low + 1e-9), math.ceil(high - 1e-9), lines, missing)
