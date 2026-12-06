"""Specialized commercial POI records and deny-by-default review permissions."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

TAXONOMY = {
    "restaurant": ("general_restaurant", "traditional_greek", "traditional_tavern", "fish_tavern",
                   "seafood_restaurant", "tsipouradiko", "ouzeri", "meze_restaurant", "grill_house",
                   "fine_dining", "pizzeria", "italian_restaurant", "international_restaurant",
                   "hotel_restaurant", "beachfront_restaurant"),
    "fast_food": ("souvlaki", "gyros", "burger", "street_food", "sandwich", "takeaway", "fast_food_restaurant"),
    "cafe": ("coffee_shop", "kafeneio", "brunch_cafe", "specialty_coffee", "beach_cafe"),
    "bar": ("general_bar", "cocktail_bar", "wine_bar", "pub", "beer_bar", "beach_bar", "beach_club",
            "lounge_bar", "nightclub", "live_music_venue"),
    "dessert_bakery": ("ice_cream", "gelateria", "pastry_shop", "creperie", "waffle_shop",
                       "traditional_desserts", "bakery", "traditional_pies"),
    "local_gastronomy": ("traditional_products", "winery", "wine_tasting", "olive_oil_visits",
                        "honey_visits", "food_market", "farm_shop", "gastronomic_experience"),
}
CATEGORY_KEYS = set(TAXONOMY) | {category for children in TAXONOMY.values() for category in children}
DIETARY = ("vegetarian", "vegan", "gluten_free")
RELATION_TYPES = Literal["beach", "hotel", "attraction"]


class EstablishmentFact(BaseModel):
    # Omitted values remain unknown; false is a sourced negative observation.
    attribute: str = Field(pattern=r"^(category|cuisine|diet|service|status|contact):[a-z][a-z0-9_]*$")
    value: bool | str | None = None
    source_id: str
    checked_on: date
    valid_until: date | None = None
    confidence: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def check_value(self) -> EstablishmentFact:
        kind, key = self.attribute.split(":")
        if kind == "category" and key not in CATEGORY_KEYS:
            raise ValueError(f"unknown establishment category {key}")
        if kind == "diet" and key not in DIETARY:
            raise ValueError(f"unknown dietary option {key}")
        if kind in ("category", "cuisine", "diet", "service") and self.value is not None and type(self.value) is not bool:
            raise ValueError("classification, cuisine, dietary and service facts require a Boolean or null")
        if self.valid_until and self.valid_until < self.checked_on:
            raise ValueError("fact expires before its check date")
        return self


class ExternalIdentity(BaseModel):
    provider: str
    external_id: str = Field(min_length=1)
    source_id: str
    url: str | None = None
    confidence: float = Field(ge=0, le=1)
    checked_on: date


class PoiRelationship(BaseModel):
    place_id: str
    kind: RELATION_TYPES
    source_id: str
    checked_on: date
    confidence: float = Field(ge=0, le=1)


class EstablishmentProfile(BaseModel):
    village: str | None = None
    municipality: str | None = None
    geometry: dict | None = None
    descriptions: dict[str, str] = Field(default_factory=dict)
    facts: list[EstablishmentFact] = Field(default_factory=list)
    external_ids: list[ExternalIdentity] = Field(default_factory=list)
    relationships: list[PoiRelationship] = Field(default_factory=list)


@dataclass(frozen=True)
class ProviderPolicy:
    url: str
    licence: str = "Unconfirmed"
    capabilities: frozenset[str] = frozenset()
    can_store_identifier: bool = False
    can_store_rating: bool = False
    can_store_review_count: bool = False
    can_store_review_text: bool = False
    can_cache: bool = False
    cache_ttl_seconds: int = 0
    can_translate: bool = False
    can_summarize: bool = False
    can_compute_sentiment: bool = False
    can_generate_embeddings: bool = False
    can_use_for_rag: bool = False
    can_redistribute: bool = False
    requires_attribution: bool = True
    requires_author_attribution: bool = False
    requires_source_link: bool = True
    reviewed_on: date | None = None


PROVIDERS = {
    "openstreetmap": ProviderPolicy("https://www.openstreetmap.org/copyright", licence="ODbL",
                                    capabilities=frozenset({"discover", "resolve"}), can_store_identifier=True,
                                    can_cache=True, cache_ttl_seconds=604800, reviewed_on=date(2026, 12, 6)),
    "google": ProviderPolicy("https://developers.google.com/maps/documentation/places/web-service/policies",
                             capabilities=frozenset({"link"}), can_store_identifier=True,
                             requires_author_attribution=True, reviewed_on=date(2026, 12, 6)),
    "tripadvisor": ProviderPolicy("https://www.tripadvisor.com/developers", requires_author_attribution=True),
    "foursquare": ProviderPolicy("https://docs.foursquare.com/"),
    "yelp": ProviderPolicy("https://docs.developer.yelp.com/"),
    "manual": ProviderPolicy("https://camplouisa.gr", licence="Operator-curated sources",
                             capabilities=frozenset({"resolve"}), can_store_identifier=True),
    "first_party": ProviderPolicy("https://camplouisa.gr", licence="Requires consent per review",
                                  capabilities=frozenset({"review_import"}), can_compute_sentiment=True),
}


def effective_facts(profile: EstablishmentProfile, day: date, today: date) -> dict[str, EstablishmentFact]:
    """Accept sourced values, suppress close-confidence contradictions and expired records."""
    groups: dict[str, list[EstablishmentFact]] = {}
    for fact in profile.facts:
        if (fact.value is not None and fact.checked_on <= today and (today - fact.checked_on).days <= 730
                and (fact.valid_until is None or day <= fact.valid_until)):
            groups.setdefault(fact.attribute, []).append(fact)
    accepted = {}
    for key, records in groups.items():
        best = max(records, key=lambda x: (x.confidence, x.checked_on, x.source_id))
        if best.confidence >= .8 and not any(
            x.value != best.value and best.confidence - x.confidence < .15 for x in records
        ):
            accepted[key] = best
    return accepted


def classifications(facts: dict[str, EstablishmentFact]) -> list[str]:
    assigned = {key.split(":")[1] for key, fact in facts.items() if key.startswith("category:") and fact.value is True}
    return sorted(assigned | {parent for parent, children in TAXONOMY.items() if assigned.intersection(children)})
