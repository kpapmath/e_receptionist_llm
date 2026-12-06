"""Typed catalog records shared by the repository, importer and handlers."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

Category = Literal["beach", "attraction", "village", "trail", "restaurant", "cafe", "bar", "campsite"]
PriceKind = Literal["food", "drink", "admission", "parking", "beach_equipment", "transport", "other"]
PriceUnit = Literal["per_person", "per_item", "per_vehicle", "per_set", "per_group"]
SourceKind = Literal["municipality", "business", "map", "campsite", "other"]
NoticeKind = Literal["closure", "access", "event"]
Mode = Literal["driving", "walking"]


class Source(BaseModel):
    id: str
    url: str
    title: str
    kind: SourceKind
    checked_on: date
    published_on: date | None = None


class OpeningHours(BaseModel):
    season_start: str = "01-01"
    season_end: str = "12-31"
    weekdays: str = "0123456"
    opens: str | None = None
    closes: str | None = None
    closed: bool = False
    source_id: str
    checked_on: date


class Price(BaseModel):
    kind: PriceKind
    item_el: str
    item_en: str
    low_eur: float = Field(ge=0)
    high_eur: float = Field(ge=0)
    unit: PriceUnit
    people_per_unit: int = Field(default=1, ge=1)
    shared: bool = False
    valid_from: date | None = None
    valid_to: date | None = None
    is_sample: bool = False
    source_id: str
    checked_on: date

    @model_validator(mode="after")
    def _range(self) -> "Price":
        if self.high_eur < self.low_eur:
            raise ValueError("high_eur must be >= low_eur")
        return self

    def item(self, lang: str) -> str:
        return self.item_el if lang == "el" else self.item_en


class Notice(BaseModel):
    id: str
    place_id: str | None = None
    kind: NoticeKind
    modes: list[Mode] = ["driving", "walking"]
    title_el: str
    title_en: str
    valid_from: date
    valid_to: date | None = None
    source_id: str
    checked_on: date

    def active_on(self, day: date) -> bool:
        return self.valid_from <= day and (self.valid_to is None or day <= self.valid_to)

    def title(self, lang: str) -> str:
        return self.title_el if lang == "el" else self.title_en


class Place(BaseModel):
    id: str
    category: Category
    name_el: str
    name_en: str
    lat: float
    lon: float
    access_lat: float | None = None
    access_lon: float | None = None
    access_kind: Literal["entrance", "parking", "trailhead", "centre"] | None = None
    description_el: str | None = None
    description_en: str | None = None
    accessibility: str | None = None
    seasonality: str | None = None
    review_status: Literal["reviewed", "unverified"] = "unverified"
    checked_on: date
    source_id: str | None = None
    aliases: list[str] = []
    hours: list[OpeningHours] = []
    prices: list[Price] = []

    def name(self, lang: str) -> str:
        return self.name_el if lang == "el" else self.name_en

    def description(self, lang: str) -> str | None:
        return self.description_el if lang == "el" else self.description_en

    @property
    def route_point(self) -> tuple[float, float]:
        if self.access_lat is not None and self.access_lon is not None:
            return self.access_lat, self.access_lon
        return self.lat, self.lon


class CatalogFile(BaseModel):
    """Shape of a reviewed YAML snapshot passed to the importer."""

    snapshot_date: date
    sources: list[Source]
    places: list[Place]
    notices: list[Notice] = []
