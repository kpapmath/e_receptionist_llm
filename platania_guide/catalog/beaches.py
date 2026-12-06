"""Dated observations and deterministic facility classifications."""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

BeachFacility = Literal[
    "sunbeds", "umbrellas", "furniture", "toilets", "showers", "changing_rooms",
    "food", "drinks", "lifeguard", "parking", "accessibility", "wheelchair",
    "water_sports", "waste_disposal", "first_aid", "public_access", "guest_only",
    "blue_flag", "family_friendly", "cocktails", "beach_service", "music", "entertainment",
    "reservations", "premium_seating", "minimum_spend", "managed_beach", "association",
]


class FacilityEvidence(BaseModel):
    attribute: BeachFacility
    available: bool | None = None
    source_id: str
    checked_on: date
    confidence: float = Field(ge=0, le=1)
    method: Literal["authority", "operator", "mapped", "corroborated", "directory"]
    external_id: str | None = None
    source_license: str | None = None
    valid_from: date | None = None
    valid_to: date | None = None
    months: list[int] = Field(default_factory=list)
    note: str | None = None

    @model_validator(mode="after")
    def check_period(self) -> FacilityEvidence:
        if self.valid_from and self.valid_to and self.valid_from > self.valid_to:
            raise ValueError("evidence start follows end")
        if any(month not in range(1, 13) for month in self.months):
            raise ValueError("evidence months must be 1–12")
        return self


class BeachSection(BaseModel):
    id: str
    kind: Literal["beach_club", "resort_beach"]
    name_el: str
    name_en: str
    venue_id: str | None = None
    operator_type: Literal["independent", "hotel", "resort", "holiday_village", "accommodation"]
    status: Literal["permanent", "seasonal", "temporary_closed", "permanent_closed", "planned", "unknown"] = "unknown"
    operating_months: list[int] = Field(default_factory=list)
    status_checked_on: date | None = None
    access_el: str | None = None
    access_en: str | None = None
    identity_confidence: float = Field(ge=0, le=1)
    location_confidence: float = Field(ge=0, le=1)
    status_confidence: float | None = Field(default=None, ge=0, le=1)
    evidence: list[FacilityEvidence] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_status(self) -> BeachSection:
        if any(month not in range(1, 13) for month in self.operating_months):
            raise ValueError("operating months must be 1–12")
        if self.status != "unknown" and (self.status_checked_on is None or self.status_confidence is None):
            raise ValueError("operational status needs a check date and confidence")
        return self


class BeachProfile(BaseModel):
    municipality: str | None = None
    nearest_village: str | None = None
    coast: Literal["aegean", "pagasetic"] | None = None
    surface: str | None = None
    geometry: dict | None = None  # optional GeoJSON from the map source
    map_id: str | None = None
    identity_confidence: float | None = Field(default=None, ge=0, le=1)
    location_confidence: float | None = Field(default=None, ge=0, le=1)
    evidence: list[FacilityEvidence] = Field(default_factory=list)
    sections: list[BeachSection] = Field(default_factory=list)


class BeachRules(BaseModel):
    acceptance: float = Field(default=0.8, ge=0, le=1)
    provisional: float = Field(default=0.6, ge=0, le=1)
    conflict_margin: float = Field(default=0.15, ge=0, le=1)
    max_age_days: int = Field(default=730, ge=1)
    full_service_required: tuple[BeachFacility, ...] = ("toilets", "showers", "food", "drinks")
    full_service_extras: tuple[BeachFacility, ...] = ("parking", "lifeguard", "changing_rooms", "accessibility",
                                                     "water_sports", "waste_disposal", "first_aid")
    full_service_min_extras: int = Field(default=1, ge=0)
    candidate_distance_m: int = Field(default=300, ge=1)

    @model_validator(mode="after")
    def check_thresholds(self) -> BeachRules:
        if self.provisional > self.acceptance or self.full_service_min_extras > len(set(self.full_service_extras)):
            raise ValueError("invalid beach classification thresholds")
        return self


def facility_status(evidence: list[FacilityEvidence], day: date, today: date, rules: BeachRules) -> dict:
    by_attribute = defaultdict(list)
    for record in evidence:
        if (record.available is not None and record.checked_on <= today
                and (today - record.checked_on).days <= rules.max_age_days
                and (record.valid_from is None or record.valid_from <= day)
                and (record.valid_to is None or day <= record.valid_to)
                and (not record.months or day.month in record.months)):
            by_attribute[record.attribute].append(record)
    result = {}
    for attribute in dict.fromkeys(record.attribute for record in evidence):
        records = sorted(by_attribute[attribute], key=lambda r: (-r.confidence, -r.checked_on.toordinal(), r.source_id))
        if not records:
            result[attribute] = {"value": None, "confidence": None, "status": "review", "sources": []}
            continue
        best = records[0]
        conflict = any(r.available != best.available and r.confidence >= rules.provisional
                       and best.confidence - r.confidence < rules.conflict_margin for r in records)
        status = ("conflict" if conflict else "accepted" if best.confidence >= rules.acceptance
                  else "provisional" if best.confidence >= rules.provisional else "review")
        result[attribute] = {"value": best.available if status == "accepted" else None,
                             "confidence": best.confidence, "status": status,
                             "sources": list(dict.fromkeys(r.source_id for r in records))}
    return result


def _positive(facilities: dict) -> set[str]:
    return {key for key, record in facilities.items() if record["value"] is True}


def classify(profile: BeachProfile, day: date, today: date, rules: BeachRules) -> dict:
    result = _classify(profile, day, today, rules)
    if rules.provisional < rules.acceptance:
        candidates = _classify(profile, day, today, rules.model_copy(update={"acceptance": rules.provisional}))
        provisional = {key: value for key, value in candidates["classes"].items() if key not in result["classes"]}
        result["provisional_classes"] = provisional
        if provisional and not result["classes"]:
            result["classification_status"] = "provisional"
    return result


def _classify(profile: BeachProfile, day: date, today: date, rules: BeachRules) -> dict:
    facilities = facility_status(profile.evidence, day, today, rules)
    classes, sections = {}, []

    def add(kind: str, keys: set[str], records: dict, ceiling: float = 1.0, section_id: str | None = None):
        confidence = min([ceiling, *(records[key]["confidence"] for key in keys)])
        previous = classes.get(kind)
        if previous is None or confidence > previous["confidence"]:
            classes[kind] = {"confidence": confidence, "attributes": sorted(keys), "section_id": section_id,
                             "sources": sorted({source for key in keys for source in records[key]["sources"]})}

    beach_confidence = min(profile.identity_confidence or 0, profile.location_confidence or 0)
    positive = _positive(facilities)
    equipment = {"sunbeds", "umbrellas", "furniture"} & positive
    if beach_confidence >= rules.acceptance and equipment:
        add("equipped", equipment, facilities, beach_confidence)
        extras = sorted(set(rules.full_service_extras) & positive)
        required = set(rules.full_service_required)
        if required <= positive and len(extras) >= rules.full_service_min_extras:
            add("full_service", required | equipment | set(extras), facilities, beach_confidence)

    for section in profile.sections:
        records = facility_status(section.evidence, day, today, rules)
        positive = _positive(records)
        section_confidence = min(beach_confidence, section.identity_confidence, section.location_confidence)
        status_fresh = (section.status_checked_on is not None and section.status_checked_on <= today
                        and (today - section.status_checked_on).days <= rules.max_age_days
                        and (section.status_confidence or 0) >= rules.acceptance)
        status = section.status if status_fresh else "unknown"
        operating = (status not in ("temporary_closed", "permanent_closed", "planned")
                     and (not section.operating_months or day.month in section.operating_months))
        qualified = False
        if operating and section_confidence >= rules.acceptance and "association" in positive:
            equipment = {"sunbeds", "umbrellas", "furniture"} & positive
            if equipment:
                add("equipped", equipment | {"association"}, records, section_confidence, section.id)
            if section.kind == "resort_beach":
                keys = equipment | ({"beach_service"} & positive)
                if section.operator_type != "independent" and "managed_beach" in positive and keys:
                    add(section.kind, keys | {"association", "managed_beach"}, records, section_confidence, section.id)
                    qualified = True
            else:
                refreshments = {"food", "drinks"} & positive
                service = {"cocktails", "music", "entertainment", "reservations", "beach_service",
                           "premium_seating", "minimum_spend"} & positive
                if equipment and refreshments and service:
                    add(section.kind, equipment | refreshments | service | {"association"}, records,
                        section_confidence, section.id)
                    qualified = True
        sections.append({"id": section.id, "kind": section.kind, "venue_id": section.venue_id,
                         "status": status, "association_confidence": records.get("association", {}).get("confidence"),
                         "qualified": qualified, "facilities": records})
    return {"facilities": facilities, "classes": classes, "sections": sections,
            "classification_status": "accepted" if classes else "review"}
