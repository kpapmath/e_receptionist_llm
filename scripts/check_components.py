#!/usr/bin/env python3
"""Test each local component on its own and record latency (plan step 1).

    .venv/bin/python scripts/check_components.py [--json results.json]

Checks: language model extraction (Greek + English), Valhalla driving and walking
routes from the configured origin, text-to-speech in each released language, and a
speech round trip (synthesized audio -> whisper.cpp). Run it again with the network
disconnected to confirm offline operation.
"""

from __future__ import annotations

import argparse
import json
import platform
import resource
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from platania_guide.config import get_settings  # noqa: E402
from platania_guide.llm import ExtractionError, LlamaServerExtractor  # noqa: E402
from platania_guide.routing import RouteUnavailable, ValhallaRouter  # noqa: E402
from platania_guide.speech.stt import TranscriptionError, WhisperCppSTT  # noqa: E402
from platania_guide.speech.tts import SynthesisError, build_tts  # noqa: E402

QUESTIONS = {
    "el": "Πώς πάω στη Μηλίνα με τα πόδια;",
    "en": "Can you recommend a beach near Platania for 2 people?",
}
SPOKEN = {"el": "Πώς πάω στην Αργαλαστή;", "en": "How do I get to Argalasti?"}
MILINA = (39.1653, 23.2183)  # unverified seed coordinate; replace with a reviewed fixture


def timed(fn):
    t0 = time.perf_counter()
    try:
        return fn(), (time.perf_counter() - t0) * 1000, None
    except Exception as exc:  # noqa: BLE001
        return None, (time.perf_counter() - t0) * 1000, f"{type(exc).__name__}: {exc}"


def llama_server_peak_rss_mb() -> float | None:
    try:
        pid = subprocess.run(["pgrep", "-f", "llama-server"], capture_output=True, text=True).stdout.split()[0]
        for line in Path(f"/proc/{pid}/status").read_text().splitlines():
            if line.startswith("VmHWM:"):
                return int(line.split()[1]) / 1024
    except (IndexError, OSError):
        pass
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", type=Path)
    args = ap.parse_args()
    s = get_settings()
    results: dict = {"date": date.today().isoformat(), "platform": platform.platform(),
                     "machine": platform.machine(), "checks": []}

    def record(name, ok, ms, detail):
        results["checks"].append({"name": name, "ok": ok, "ms": round(ms), "detail": detail})
        print(f"{'PASS' if ok else 'FAIL'}  {name:<28} {ms:8.0f} ms  {detail}")

    llm = LlamaServerExtractor(s)
    if llm.available():
        for lang, q in QUESTIONS.items():
            out, ms, err = timed(lambda q=q: llm.extract(q, date.today()))
            record(f"llm extract [{lang}]", err is None, ms, err or out.model_dump(exclude_defaults=True))
    else:
        record("llm", False, 0, f"llama-server not reachable at {s.llm.base_url}")

    router = ValhallaRouter(s)
    origin = (s.origin.default.lat, s.origin.default.lon)
    if router.available():
        for mode in ("driving", "walking"):
            out, ms, err = timed(lambda m=mode: router.route(origin, MILINA, m, "en-GB"))
            detail = err or f"{out.distance_km:.1f} km, {out.duration_min:.0f} min, {len(out.steps)} steps"
            record(f"route {mode}", err is None, ms, detail)
    else:
        record("routing", False, 0, f"Valhalla not reachable at {s.routing.base_url}")

    tts = build_tts(s)
    stt = WhisperCppSTT(s)
    for lang in s.languages.released:
        audio, ms, err = timed(lambda lang=lang: tts.synthesize(SPOKEN[lang], lang))
        record(f"tts [{lang}] ({tts.name})", err is None, ms, err or f"{len(audio or b'')} bytes")
        if audio and stt.available():
            out, ms, err = timed(lambda a=audio, lang=lang: stt.transcribe(_to_16k(a, s.speech.stt.ffmpeg), lang))
            record(f"stt round trip [{lang}]", err is None, ms, err or repr(out.text))
    if not stt.available():
        record("stt", False, 0, f"whisper-cli or model missing ({s.speech.stt.model})")

    results["llama_server_peak_rss_mb"] = llama_server_peak_rss_mb()
    results["this_process_peak_rss_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (
        1024 * 1024 if sys.platform == "darwin" else 1024)
    print(f"llama-server peak RSS: {results['llama_server_peak_rss_mb'] or 'n/a'} MB")
    if args.json:
        args.json.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if all(c["ok"] for c in results["checks"]) else 1


def _to_16k(wav: bytes, ffmpeg: str) -> bytes:
    """TTS output is 22 kHz; whisper.cpp wants 16 kHz mono."""
    proc = subprocess.run([ffmpeg, "-loglevel", "error", "-i", "pipe:0", "-ar", "16000", "-ac", "1",
                           "-f", "wav", "pipe:1"], input=wav, capture_output=True, check=True)
    return proc.stdout


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ExtractionError, RouteUnavailable, SynthesisError, TranscriptionError) as exc:
        print(exc, file=sys.stderr)
        raise SystemExit(1)
