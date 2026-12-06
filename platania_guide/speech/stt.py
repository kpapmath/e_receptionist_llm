"""Speech-to-text through the whisper.cpp CLI. Temporary audio is deleted after use."""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from ..config import Settings

log = logging.getLogger(__name__)


class TranscriptionError(RuntimeError):
    pass


@dataclass
class Transcript:
    text: str
    language: str | None


class SpeechToText(Protocol):
    def available(self) -> bool: ...
    def transcribe(self, audio: bytes, language: str | None) -> Transcript: ...


def _is_wav_16k_mono(audio: bytes) -> bool:
    if len(audio) < 44 or audio[:4] != b"RIFF" or audio[8:12] != b"WAVE":
        return False
    channels = int.from_bytes(audio[22:24], "little")
    rate = int.from_bytes(audio[24:28], "little")
    bits = int.from_bytes(audio[34:36], "little")
    return channels == 1 and rate == 16000 and bits == 16


class WhisperCppSTT:
    def __init__(self, settings: Settings):
        cfg = settings.speech.stt
        self.binary = str(settings.resolve_path(cfg.binary)) if ("/" in cfg.binary or "\\" in cfg.binary) else cfg.binary
        self.model = settings.resolve_path(cfg.model)
        self.ffmpeg = cfg.ffmpeg
        self.timeout = cfg.timeout_s
        self.released = settings.languages.released

    def available(self) -> bool:
        return bool(shutil.which(self.binary)) and self.model.exists()

    def transcribe(self, audio: bytes, language: str | None) -> Transcript:
        if not self.available():
            raise TranscriptionError("whisper.cpp binary or model missing")
        with tempfile.TemporaryDirectory(prefix="guide-stt-") as tmp:
            tmpdir = Path(tmp)
            wav = tmpdir / "input.wav"
            if _is_wav_16k_mono(audio):
                wav.write_bytes(audio)
            else:
                # The browser sends 16 kHz mono WAV; other formats need ffmpeg.
                if not shutil.which(self.ffmpeg):
                    raise TranscriptionError("audio is not 16 kHz mono WAV and ffmpeg is not installed")
                src = tmpdir / "input.bin"
                src.write_bytes(audio)
                self._run([self.ffmpeg, "-loglevel", "error", "-y", "-i", str(src), "-ar", "16000", "-ac", "1",
                           "-c:a", "pcm_s16le", str(wav)])
            out_base = tmpdir / "out"
            lang = language if language in self.released else "auto"
            self._run([self.binary, "-m", str(self.model), "-f", str(wav), "-l", lang, "-oj", "-of",
                       str(out_base), "-np", "-nt"])
            try:
                data = json.loads((tmpdir / "out.json").read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                raise TranscriptionError("whisper.cpp produced no JSON output") from exc
        # TemporaryDirectory has removed the audio at this point.
        text = " ".join(seg.get("text", "").strip() for seg in data.get("transcription", [])).strip()
        detected = data.get("result", {}).get("language") or (None if lang == "auto" else lang)
        return Transcript(text=text, language=detected)

    def _run(self, cmd: list[str]) -> None:
        try:
            # CREATE_NO_WINDOW: no console window flashes up on Windows (0 elsewhere).
            proc = subprocess.run(cmd, capture_output=True, timeout=self.timeout, check=False,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise TranscriptionError(f"{Path(cmd[0]).name} failed: {type(exc).__name__}") from exc
        if proc.returncode != 0:
            log.warning("%s exited %s: %s", Path(cmd[0]).name, proc.returncode, proc.stderr[-300:])
            raise TranscriptionError(f"{Path(cmd[0]).name} exited with {proc.returncode}")


class NoSTT:
    def available(self) -> bool:
        return False

    def transcribe(self, audio: bytes, language: str | None) -> Transcript:
        raise TranscriptionError("speech input disabled")


def build_stt(settings: Settings) -> SpeechToText:
    return WhisperCppSTT(settings) if settings.speech.stt.backend == "whisper_cpp" else NoSTT()
