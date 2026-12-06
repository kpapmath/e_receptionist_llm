#!/usr/bin/env python3
"""Score an intent extractor on the golden questions (tests/golden/questions.yaml).

    .venv/bin/python scripts/eval_extractor.py              # configured llama-server model
    .venv/bin/python scripts/eval_extractor.py --rules      # keyword baseline (no catalog names,
                                                            # so place-only questions score lower)

Use it to compare Qwen3 4B Q4_K_M with 1.7B Q8_0: keep the smaller model only
if it matches the larger one on Greek and English cases.
"""

from __future__ import annotations

import argparse
import statistics
import sys
import time
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from platania_guide.config import get_settings  # noqa: E402
from platania_guide.llm import ExtractionError, LlamaServerExtractor, RuleBasedExtractor  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rules", action="store_true")
    args = ap.parse_args()
    s = get_settings()
    ex = RuleBasedExtractor() if args.rules else LlamaServerExtractor(s)
    if not ex.available():
        print(f"extractor {ex.name} unavailable", file=sys.stderr)
        return 1
    cases = yaml.safe_load((ROOT / "tests/golden/questions.yaml").read_text(encoding="utf-8"))
    per_lang: dict[str, list[bool]] = {}
    latencies = []
    for c in cases:
        t0 = time.perf_counter()
        try:
            r = ex.extract(c["message"], date.today())
            got = r.intent
            ok = got == c["intent"] and all(getattr(r, f) == c[f] for f in ("category", "mode", "party_size") if f in c)
        except ExtractionError as e:
            got, ok = f"ERROR {e}", False
        latencies.append((time.perf_counter() - t0) * 1000)
        per_lang.setdefault(c["lang"], []).append(ok)
        print(f"{'ok ' if ok else 'BAD'} [{c['lang']}] {latencies[-1]:6.0f} ms  want={c['intent']:<13} got={got:<13} {c['message'][:60]}")
    print()
    for lang, oks in per_lang.items():
        print(f"{lang}: {sum(oks)}/{len(oks)} correct")
    print(f"latency median {statistics.median(latencies):.0f} ms, max {max(latencies):.0f} ms  ({ex.name})")
    return 0 if all(all(v) for v in per_lang.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
