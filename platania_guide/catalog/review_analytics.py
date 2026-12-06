"""Offline summaries for authorized first-party review exports only."""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from ..text import fold
from .establishments import PROVIDERS

# Exact words limit incidental matches. This small lexicon is deliberately conservative.
WORDS = {
    "en": ("good great delicious excellent friendly fresh tasty", "bad terrible rude cold overpriced stale poor"),
    "el": ("καλο εξαιρετικο νοστιμο φρεσκο υπεροχο ευγενικο", "κακο απαραδεκτο κρυο ακριβο αγενης χαλια"),
    "de": ("gut lecker frisch freundlich wunderbar ausgezeichnet", "schlecht teuer unfreundlich kalt enttauschend"),
    "fr": ("bon delicieux frais excellent aimable superbe", "mauvais froid cher mediocre impoli"),
    "it": ("buono delizioso fresco gentile ottimo", "cattivo freddo caro pessimo scortese"),
    "nl": ("goed heerlijk vers vriendelijk geweldig", "slecht koud duur onbeleefd matig"),
    "pl": ("dobry pyszne swieze mily swietnie", "zly zimne drogo nieuprzejmy kiepsko"),
    "ro": ("bun delicios proaspat amabil excelent", "rau rece scump nepoliticos slab"),
    "bg": ("добро вкусно прясно любезно отлично", "лошо студено скъпо грубо ужасно"),
    "sr": ("dobro ukusno sveze ljubazno odlicno", "lose hladno skupo nepristojno uzasno"),
}
ASPECTS = {
    "food_quality": "food dish meal φαγητο πιατο essen gericht nourriture plat cibo piatto eten gerecht jedzenie danie mancare fel храна ястие hrana jelo",
    "service": "service staff εξυπηρετηση προσωπικο bedienung personal personnel servizio personale bediening personeel obsluga personalul обслужване персонал usluga osoblje",
    "value": "price value τιμη τιμες preis prix prezzo prijs cena pret цена cene",
    "ambience": "atmosphere music ατμοσφαιρα μουσικη atmosphare musik ambiance musique atmosfera musica sfeer muziek muzyka muzica атмосфера музика",
}


class ReviewInput(BaseModel):
    id: str
    place_id: str
    provider: str
    consent_for_sentiment: bool = False
    consent_for_aggregate_display: bool = False
    original_language: str | None = None
    text: str = Field(max_length=8000)
    rating: int | None = Field(default=None, ge=1, le=5)
    published_at: date
    expires_at: date


class ReviewInsight(BaseModel):
    place_id: str
    provider: Literal["first_party"] = "first_party"
    sample_size: int = Field(ge=3)
    positive: int = Field(ge=0)
    neutral: int = Field(ge=0)
    negative: int = Field(ge=0)
    unscored: int = Field(ge=0)
    latest_review: date
    generated_at: date
    expires_at: date
    positive_share_interval: tuple[float, float] | None = None
    aspects: dict[Literal["food_quality", "service", "value", "ambience"],
                  dict[Literal["positive", "neutral", "negative", "unscored"], int]] = Field(default_factory=dict)
    mean_rating: float | None = Field(default=None, ge=1, le=5)
    rating_count: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def validate_summary(self) -> ReviewInsight:
        if self.positive + self.neutral + self.negative + self.unscored != self.sample_size:
            raise ValueError("review counts do not match sample size")
        for counts in self.aspects.values():
            if any(n < 0 for n in counts.values()) or not 3 <= sum(counts.values()) <= self.sample_size:
                raise ValueError("invalid aspect cohort")
        if self.latest_review > self.generated_at or self.expires_at <= self.generated_at:
            raise ValueError("invalid review aggregate dates")
        if ((self.mean_rating is None and self.rating_count) or
                (self.mean_rating is not None and not 3 <= self.rating_count <= self.sample_size)):
            raise ValueError("invalid rating cohort")
        return self


class LocalReviewExport:
    provider_id = "first_party"

    def __init__(self, path: Path):
        self.path = path

    def records(self) -> list[dict]:
        import json

        with self.path.open(encoding="utf-8") as file:
            return [json.loads(line) for line in file if line.strip()]


def tokens(text: str) -> set[str]:
    return set(re.findall(r"[^\W\d_]+", fold(text)))


def guess_language(text: str) -> str | None:
    words = tokens(text)
    scores = sorted(((len(words & set((p + " " + n).split())), lang) for lang, (p, n) in WORDS.items()),
                    reverse=True)
    return scores[0][1] if scores[0][0] > scores[1][0] else None


def sentiment(text: str, language: str | None) -> str:
    if language not in WORDS:
        return "unscored"
    words = tokens(text)
    pos, neg = WORDS[language]
    ups, downs = len(words & set(pos.split())), len(words & set(neg.split()))
    if not (ups or downs):
        return "unscored"
    score = ups - downs
    return "positive" if score > 0 else "negative" if score < 0 else "neutral"


def _wilson(positive: int, n: int) -> tuple[float, float] | None:
    if not n:
        return None
    z = 1.96
    proportion = positive / n
    adjust = 1 + z*z/n
    midpoint = (proportion + z*z/(2*n)) / adjust
    radius = z * math.sqrt((proportion*(1-proportion) + z*z/(4*n))/n) / adjust
    return round(max(0, midpoint-radius), 3), round(min(1, midpoint+radius), 3)


def analyze(provider, today: date) -> list[ReviewInsight]:
    policy = PROVIDERS.get(provider.provider_id)
    if not policy or "review_import" not in policy.capabilities or not policy.can_compute_sentiment:
        raise ValueError("provider does not permit review analytics")
    grouped = defaultdict(list)
    seen = set()
    for raw in provider.records():
        if (raw.get("provider") != provider.provider_id or raw.get("consent_for_sentiment") is not True
                or raw.get("consent_for_aggregate_display") is not True):
            continue
        review = ReviewInput.model_validate(raw)
        if review.id in seen:
            continue
        seen.add(review.id)
        if review.published_at <= today < review.expires_at and review.text.strip():
            grouped[review.place_id].append(review)
    results = []
    for place, reviews in sorted(grouped.items()):
        if len(reviews) < 3:
            continue
        counts = Counter()
        aspects = defaultdict(Counter)
        for review in reviews:
            language = review.original_language or guess_language(review.text)
            counts[sentiment(review.text, language)] += 1
            by_aspect = defaultdict(list)
            for sentence in re.split(r"[.!?;\n]+", review.text):
                words = tokens(sentence)
                for key, vocabulary in ASPECTS.items():
                    if words & set(vocabulary.split()):
                        by_aspect[key].append(sentence)
            for key, sentences in by_aspect.items():
                aspects[key][sentiment(" ".join(sentences), language)] += 1
        ratings = [r.rating for r in reviews if r.rating is not None]
        results.append(ReviewInsight(
            place_id=place, sample_size=len(reviews), generated_at=today,
            expires_at=min(r.expires_at for r in reviews), latest_review=max(r.published_at for r in reviews),
            positive=counts["positive"], neutral=counts["neutral"], negative=counts["negative"],
            unscored=counts["unscored"], positive_share_interval=_wilson(counts["positive"], len(reviews)-counts["unscored"]),
            mean_rating=round(sum(ratings)/len(ratings), 2) if len(ratings) >= 3 else None,
            rating_count=len(ratings) if len(ratings) >= 3 else 0,
            aspects={key: dict(values) for key, values in aspects.items() if sum(values.values()) >= 3}))
    return results
