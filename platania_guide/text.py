"""Accent folding and Greek/Latin transliteration for place-name search."""

from __future__ import annotations

import re
import unicodedata

_GREEK_DIGRAPHS = [
    ("ου", "u"), ("μπ", "b"), ("ντ", "d"), ("γγ", "ng"), ("γκ", "g"), ("τσ", "ts"),
    ("τζ", "tz"), ("αι", "e"), ("ει", "i"), ("οι", "i"), ("υι", "i"), ("αυ", "av"), ("ευ", "ev"),
]
_GREEK_LETTERS = {
    "α": "a", "β": "v", "γ": "g", "δ": "d", "ε": "e", "ζ": "z", "η": "i", "θ": "th",
    "ι": "i", "κ": "k", "λ": "l", "μ": "m", "ν": "n", "ξ": "x", "ο": "o", "π": "p",
    "ρ": "r", "σ": "s", "ς": "s", "τ": "t", "υ": "i", "φ": "f", "χ": "h", "ψ": "ps", "ω": "o",
}
# Collapse common Latin spelling variants so "Tsagkarada", "Tsagarada" and
# "Τσαγκαράδα" share one key.
_LATIN_VARIANTS = [
    ("ch", "h"), ("kh", "h"), ("ph", "f"), ("ou", "u"), ("oo", "u"), ("ee", "i"),
    ("y", "i"), ("gk", "g"), ("mp", "b"), ("nt", "d"), ("ai", "e"), ("ei", "i"), ("oi", "i"),
    ("c", "k"), ("w", "v"), ("ng", "g"),
]
_NON_WORD = re.compile(r"[^0-9a-zͰ-Ͽ]+")


def fold(text: str) -> str:
    """Lowercase and strip accents/diacritics, keeping the script."""
    decomposed = unicodedata.normalize("NFD", text.casefold())
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return unicodedata.normalize("NFC", stripped)


def transliterate(text: str) -> str:
    out = fold(text)
    for gr, lat in _GREEK_DIGRAPHS:
        out = out.replace(gr, lat)
    return "".join(_GREEK_LETTERS.get(ch, ch) for ch in out)


def search_key(text: str) -> str:
    """Script-independent key: folded, transliterated, variant-collapsed, single-spaced."""
    out = transliterate(text)
    out = _NON_WORD.sub(" ", out)
    for a, b in _LATIN_VARIANTS:
        out = out.replace(a, b)
    out = re.sub(r"([a-z])\1+", r"\1", out)  # collapse double letters
    # Drop a final -s so Greek nominative/accusative forms match
    # ("Άγιος Νικόλαος" / "στον Άγιο Νικόλαο", "Πλατανιάς" / "Πλατανιά").
    return " ".join(w[:-1] if len(w) > 3 and w.endswith("s") else w for w in out.split())


def contains_greek(text: str) -> bool:
    return any("Ͱ" <= ch <= "Ͽ" or "ἀ" <= ch <= "῿" for ch in text)
