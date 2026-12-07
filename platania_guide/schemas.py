"""API and model-output schemas."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

Lang = Literal["el", "en", "de", "fr", "it", "nl", "pl", "ro", "bg", "sr"]
Intent = Literal["recommend", "directions", "visit_details", "visit_cost", "outing", "greeting", "unrelated", "unclear"]
CategoryField = Literal["beach", "attraction", "village", "trail", "restaurant", "cafe", "bar", "medical", "atm",
                       "island", "rental", "activity", "event", "airport", "dessert"]
CostItem = Literal["food", "drink", "admission", "parking", "beach_equipment", "transport"]
ModeField = Literal["driving", "walking", "public_transport"]


class ExtractedRequest(BaseModel):
    """Fields the language model may return. Everything else is decided in Python."""

    language: Lang | Literal["other"] = "en"
    intent: Intent = "unclear"
    has_unrelated_part: bool = False
    destination: str | None = Field(default=None, max_length=120)
    category: CategoryField | None = None
    origin: str | None = Field(default=None, max_length=120)
    mode: ModeField | None = None
    date: str | None = Field(default=None, max_length=10, description="ISO date YYYY-MM-DD")
    party_size: int | None = Field(default=None, ge=1, le=50)
    cost_items: list[CostItem] = Field(default_factory=list, max_length=6)


class ChatContext(BaseModel):
    """State the browser echoes back so follow-up questions can refer to the last place."""

    last_place_id: str | None = Field(default=None, max_length=80)
    party_size: int | None = Field(default=None, ge=1, le=50)
    # Answers to multiple-choice follow-ups ({"distance": ["walk"], "food": ["seafood"]}).
    # Unknown groups or options are dropped by personalize.clean().
    prefs: dict[str, list[str]] = Field(default_factory=dict, max_length=32)


class BrowseAction(BaseModel):
    place_id: str | None = Field(default=None, max_length=80)
    visit_date: date | None = None
    offset: int = Field(default=0, ge=0)
    wide: bool = False


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    language: Lang | Literal["auto"] = "auto"
    origin_id: str | None = Field(default=None, max_length=80)
    date: str | None = Field(default=None, max_length=10)
    context: ChatContext = Field(default_factory=ChatContext)
    via_voice: bool = False
    browse: BrowseAction | None = None


class SourceRef(BaseModel):
    title: str
    url: str
    checked_on: str


class RouteView(BaseModel):
    mode: Literal["driving", "walking"]
    origin: str
    destination: str
    distance_km: float
    duration_min: float
    straight_line_km: float
    steps: list[str]


class CostLine(BaseModel):
    item: str
    low_eur: float
    high_eur: float
    shared: bool
    note: str = ""


class CostView(BaseModel):
    party_size: int
    per_person_low: int
    per_person_high: int
    lines: list[CostLine]
    missing: list[str]
    partial: bool


class Link(BaseModel):
    label: str
    url: str


class MapLink(Link):
    pass


class FollowUpOption(BaseModel):
    id: str
    label: str
    selected: bool = False
    send: str | None = None  # next-step chip: clicking sends this question instead of recording a choice
    browse: BrowseAction | None = None


class FollowUp(BaseModel):
    """A multiple-choice question offered under an answer; the guest answers with a click."""

    id: str
    question: str
    multi: bool
    options: list[FollowUpOption]


class ChatResponse(BaseModel):
    id: str = ""
    language: Lang
    kind: Literal["answer", "clarify", "refusal", "out_of_area", "unavailable", "error"]
    text: str
    speech: str
    emphasize_first_line: bool = False
    places: list[dict] = []
    route: RouteView | None = None
    cost: CostView | None = None
    sources: list[SourceRef] = []
    maps: list[MapLink] = []
    context: ChatContext = Field(default_factory=ChatContext)
    notes: list[str] = []
    followups: list[FollowUp] = []
