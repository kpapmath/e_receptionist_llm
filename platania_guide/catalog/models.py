"""Typed catalog records shared by the repository, importer and handlers."""

from __future__ import annotations

import re
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from .beaches import BeachProfile
from .establishments import EstablishmentProfile
from .review_analytics import ReviewInsight

Category = Literal["beach", "attraction", "village", "trail", "restaurant", "cafe", "bar", "campsite", "medical", "atm",
                   "island", "rental", "activity", "airport"]
RentalKind = Literal["car", "scooter", "motorbike", "bicycle", "ebike", "boat"]
FoodKind = Literal["restaurant", "canteen", "beach_bar"]
Difficulty = Literal["easy", "moderate", "hard"]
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

    def title(self, lang: str) -> str:
        return self.title_el if lang == "el" else self.title_en


class Photo(BaseModel):
    """A local image in the photos directory, with the credit its licence requires."""

    file: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*\.(jpg|jpeg|png|webp)$")
    credit: str
    license: str
    source_url: str | None = None
    checked_on: date


MenuSection = Literal["starter", "salad", "main", "fish", "seafood", "meat", "pasta", "dessert", "drink", "other"]


class MenuItem(BaseModel):
    """A dish or drink from a menu, or one guests often mention in reviews (then without a price)."""

    section: MenuSection = "other"
    name_el: str
    name_en: str
    price_eur: float | None = Field(default=None, ge=0)
    unit_el: str | None = None       # e.g. "ανά άτομο", "0,5 λ."
    unit_en: str | None = None
    from_reviews: bool = False       # True: named in reviews, not taken from the official menu
    source_url: str | None = None
    checked_on: date

    def name(self, lang: str) -> str:
        return self.name_el if lang == "el" else self.name_en

    def unit(self, lang: str) -> str | None:
        return self.unit_el if lang == "el" else self.unit_en


class Rating(BaseModel):
    """A review-site rating other than Google (Tripadvisor, Restaurant Guru...), always shown with its source."""

    source: str                      # as shown to guests, e.g. "Tripadvisor"
    value: float = Field(ge=0)
    scale: float = Field(default=5, gt=0)
    count: int | None = Field(default=None, ge=0)
    url: str | None = None
    checked_on: date

    @model_validator(mode="after")
    def _within_scale(self) -> "Rating":
        if self.value > self.scale:
            raise ValueError("rating value above its scale")
        return self

    @property
    def out_of_5(self) -> float:
        return self.value * 5 / self.scale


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
    photos: list[Photo] = []  # first one is shown in replies
    # Rentals: what can be hired there.
    rental_kinds: list[RentalKind] = []
    # Shoreline establishments documented for this beach, plus linked catalog restaurants.
    food_nearby: list[FoodKind] = []
    food_source_id: str | None = None
    food_places: list[str] = []  # nearby restaurant IDs, nearest first (not stored)
    beach_profile: BeachProfile | None = None
    establishment: EstablishmentProfile | None = None
    review_insight: ReviewInsight | None = Field(default=None, exclude=True)
    # Walking trails: lat/lon is the trailhead; figures as published by the trail source.
    trail_km: float | None = Field(default=None, gt=0)
    trail_minutes: int | None = Field(default=None, gt=0)
    trail_ascent_m: int | None = Field(default=None, ge=0)
    trail_difficulty: Difficulty | None = None
    trail_end_lat: float | None = None   # where a one-way trail ends; loops leave it empty (end = start)
    trail_end_lon: float | None = None
    trail_via_lat: float | None = None   # a point the trail passes (turning point of a loop or out-and-back)
    trail_via_lon: float | None = None
    trail_url: str | None = None         # page with the trail's own map or GPS track
    # How to reach a place that has no road route (islands): ports, boats, rough journey times.
    getting_there_el: str | None = None
    getting_there_en: str | None = None
    # Google Maps star rating snapshot (restaurants, cafés, bars), typed in from Google Maps with the
    # date it was read; a rating without its check date is rejected.
    google_rating: float | None = Field(default=None, ge=1, le=5)
    google_reviews: int | None = Field(default=None, ge=0)
    google_checked_on: date | None = None
    ratings: list[Rating] = []  # other review sites, used when there is no Google rating
    menu: list[MenuItem] = []   # menu extract, shown for restaurants, cafés and bars
    # Contact telephone as published by a source ("+30 24230 86010, +30 697 730 6075"); needs the source
    # and the date it was read, like every other fact.
    phone: str | None = Field(default=None, max_length=80)
    phone_source_id: str | None = None
    phone_checked_on: date | None = None

    @property
    def has_food(self) -> bool:
        """A restaurant, canteen or beach bar is documented at or near the beach."""
        return bool(self.food_nearby or self.food_places)

    @property
    def best_rating(self) -> tuple[float, int] | None:
        """(stars out of 5, review count) used for ordering: Google first, else the first other source."""
        if self.google_rating is not None:
            return self.google_rating, self.google_reviews or 0
        if self.ratings:
            return self.ratings[0].out_of_5, self.ratings[0].count or 0
        return None

    @model_validator(mode="after")
    def _rating_dated(self) -> "Place":
        if self.google_rating is not None and self.google_checked_on is None:
            raise ValueError(f"{self.id}: google_rating needs google_checked_on")
        if self.phone and not (self.phone_source_id and self.phone_checked_on):
            raise ValueError(f"{self.id}: phone needs phone_source_id and phone_checked_on")
        return self

    def name(self, lang: str) -> str:
        return self.name_el if lang == "el" else self.name_en

    def description(self, lang: str) -> str | None:
        return self.description_el if lang == "el" else self.description_en

    def getting_there(self, lang: str) -> str | None:
        return self.getting_there_el if lang == "el" else self.getting_there_en

    @property
    def route_point(self) -> tuple[float, float]:
        if self.access_lat is not None and self.access_lon is not None:
            return self.access_lat, self.access_lon
        return self.lat, self.lon


ConnectionMode = Literal["bus", "ferry", "sea_taxi"]
_HHMM = r"^([01]\d|2[0-3]):[0-5]\d$"


class Timetable(BaseModel):
    """Departures valid between two dates on the given weekdays (Monday = 0)."""

    valid_from: date
    valid_to: date
    weekdays: str = Field(default="0123456", pattern=r"^[0-6]{1,7}$")
    outbound: list[str] = []  # departures from the connection's `from_id`
    inbound: list[str] = []   # departures from its `to_id`, back towards `from_id`

    @model_validator(mode="after")
    def _check(self) -> "Timetable":
        if self.valid_to < self.valid_from:
            raise ValueError("valid_to must be on or after valid_from")
        for tm in self.outbound + self.inbound:
            if not re.match(_HHMM, tm):
                raise ValueError(f"departure time {tm!r} must be HH:MM")
        self.outbound, self.inbound = sorted(self.outbound), sorted(self.inbound)
        return self

    def covers(self, day: date) -> bool:
        return self.valid_from <= day <= self.valid_to


class Connection(BaseModel):
    """A bus, ferry or boat link between two catalog places, with optional timetables."""

    id: str
    mode: ConnectionMode
    operator: str = ""  # shown in brackets when set; leave empty when the mode already says it (KTEL)
    from_id: str
    to_id: str
    duration_min: int | None = Field(default=None, ge=1)
    duration_max: int | None = Field(default=None, ge=1)
    summary_el: str           # frequency, season, booking: always shown
    summary_en: str
    phone: str | None = None
    timetables: list[Timetable] = []
    review_status: Literal["reviewed", "unverified"] = "unverified"
    source_id: str
    checked_on: date

    def summary(self, lang: str) -> str:
        return self.summary_el if lang == "el" else self.summary_en

    def other_end(self, place_id: str) -> str:
        return self.to_id if place_id == self.from_id else self.from_id

    def serves(self, place_id: str) -> bool:
        return place_id in (self.from_id, self.to_id)

    def timetable_on(self, day: date) -> Timetable | None:
        return next((t for t in self.timetables if t.covers(day) and str(day.weekday()) in t.weekdays), None)


EventKind = Literal["festival", "sport", "culture"]


class Event(BaseModel):
    """A dated festival, sports or cultural event held at a catalog place."""

    id: str
    kind: EventKind
    name_el: str
    name_en: str
    place_id: str
    start: date
    end: date | None = None
    annual: bool = False           # same day and month every year (fixed church feasts)
    date_confirmed: bool = True    # False: last known date; the next one is expected, not announced
    when_el: str | None = None     # replaces the date when only "early August" is known
    when_en: str | None = None
    description_el: str | None = None
    description_en: str | None = None
    review_status: Literal["reviewed", "unverified"] = "unverified"
    source_id: str
    checked_on: date

    @model_validator(mode="after")
    def _range(self) -> "Event":
        if self.end is not None and self.end < self.start:
            raise ValueError(f"{self.id}: end before start")
        return self

    def name(self, lang: str) -> str:
        return self.name_el if lang == "el" else self.name_en

    def description(self, lang: str) -> str | None:
        return self.description_el if lang == "el" else self.description_en

    def when(self, lang: str) -> str | None:
        return self.when_el if lang == "el" else self.when_en

    def next_dates(self, day: date) -> tuple[date, date] | None:
        """Start and end of the next occurrence ending on or after `day`, or None if it is over."""
        end = self.end or self.start
        if not self.annual:
            return (self.start, end) if end >= day else None
        for year in range(max(day.year, self.start.year), max(day.year, self.start.year) + 2):
            shift = year - self.start.year
            try:
                s, e = self.start.replace(year=self.start.year + shift), end.replace(year=end.year + shift)
            except ValueError:  # 29 February
                continue
            if e >= day:
                return s, e
        return None


TravelMode = Literal["driving", "motorbike", "bicycle", "walking", "boat"]


class PlaceRoute(BaseModel):
    """A precomputed journey from an origin to a place (scripts/compute_routes.py)."""

    origin_id: str
    place_id: str
    mode: TravelMode
    distance_km: float = Field(ge=0)
    duration_min: float = Field(ge=0)
    ascent_m: float | None = Field(default=None, ge=0)       # total climb along the route (terrain data)
    descent_m: float | None = Field(default=None, ge=0)
    max_slope_pct: float | None = Field(default=None, ge=0)  # steepest stretch, uphill or downhill
    method: Literal["valhalla", "sea_route"] = "valhalla"
    computed_on: date


class CatalogFile(BaseModel):
    """Shape of a reviewed YAML snapshot passed to the importer."""

    snapshot_date: date
    sources: list[Source]
    places: list[Place]
    notices: list[Notice] = []
    connections: list[Connection] = []
    events: list[Event] = []
    routes: list[PlaceRoute] = []  # usually from routes.yaml next to the catalog YAML
