"""API and model-output schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Lang = Literal["el", "en", "fr", "de", "it"]
Intent = Literal["recommend", "directions", "visit_details", "visit_cost", "outing", "greeting", "unrelated", "unclear"]
CategoryField = Literal["beach", "attraction", "village", "trail", "restaurant", "cafe", "bar"]
CostItem = Literal["food", "drink", "admission", "parking", "beach_equipment", "transport"]
ModeField = Literal["driving", "walking"]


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


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    language: Lang | Literal["auto"] = "auto"
    origin_id: str | None = Field(default=None, max_length=80)
    date: str | None = Field(default=None, max_length=10)
    context: ChatContext = Field(default_factory=ChatContext)
    via_voice: bool = False


class SourceRef(BaseModel):
    title: str
    url: str
    checked_on: str


class RouteView(BaseModel):
    mode: ModeField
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


class ChatResponse(BaseModel):
    id: str = ""
    language: Lang
    kind: Literal["answer", "clarify", "refusal", "out_of_area", "unavailable", "error"]
    text: str
    speech: str
    places: list[dict] = []
    route: RouteView | None = None
    cost: CostView | None = None
    sources: list[SourceRef] = []
    context: ChatContext = Field(default_factory=ChatContext)
    notes: list[str] = []
