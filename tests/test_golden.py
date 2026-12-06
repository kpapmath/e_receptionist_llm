from pathlib import Path

import pytest
import yaml

from platania_guide.schemas import ChatRequest

CASES = yaml.safe_load((Path(__file__).parent / "golden" / "questions.yaml").read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", CASES, ids=[c["message"][:40] for c in CASES])
def test_golden(guide, case):
    ex = guide.extractor.extract(case["message"], guide.today())
    assert ex.intent == case["intent"]
    for field in ("category", "mode", "party_size"):
        if field in case:
            assert getattr(ex, field) == case[field], field
    if case.get("mixed"):
        assert ex.has_unrelated_part
    r = guide.chat(ChatRequest(message=case["message"]))
    assert r.language == case["lang"]
    assert r.kind == case["kind"], r.text
