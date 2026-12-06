"""Text-to-speech: macOS `say` or eSpeak NG, both returning WAV bytes for the browser."""

from __future__ import annotations

import logging
import platform
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Protocol

from ..config import Settings

log = logging.getLogger(__name__)

MAX_SPEECH_CHARS = 600


class SynthesisError(RuntimeError):
    pass


class TextToSpeech(Protocol):
    name: str

    def available(self) -> bool: ...
    def synthesize(self, text: str, language: str) -> bytes: ...


class _CliTTS:
    name = "cli"
    binary = ""

    def __init__(self, voices: dict[str, str], timeout: float):
        self.voices = voices
        self.timeout = timeout

    def available(self) -> bool:
        return bool(shutil.which(self.binary))

    def command(self, voice: str, out: Path, text_file: Path) -> list[str]:
        raise NotImplementedError

    def synthesize(self, text: str, language: str) -> bytes:
        voice = self.voices.get(language)
        if not voice:
            raise SynthesisError(f"no voice configured for {language}")
        if not self.available():
            raise SynthesisError(f"{self.binary} not installed")
        with tempfile.TemporaryDirectory(prefix="guide-tts-") as tmp:
            out = Path(tmp) / "reply.wav"
            text_file = Path(tmp) / "reply.txt"
            # Text goes through a file, never through a shell or argv parsing.
            text_file.write_text(text[:MAX_SPEECH_CHARS], encoding="utf-8")
            try:
                proc = subprocess.run(self.command(voice, out, text_file), capture_output=True,
                                      timeout=self.timeout, check=False)
            except (OSError, subprocess.TimeoutExpired) as exc:
                raise SynthesisError(f"{self.binary} failed: {type(exc).__name__}") from exc
            if proc.returncode != 0 or not out.exists():
                log.warning("%s exited %s: %s", self.binary, proc.returncode, proc.stderr[-300:])
                raise SynthesisError(f"{self.binary} exited with {proc.returncode}")
            return out.read_bytes()


class SayTTS(_CliTTS):
    name = "say"
    binary = "say"

    def command(self, voice, out, text_file):
        return ["say", "-v", voice, "-f", str(text_file), "-o", str(out),
                "--file-format=WAVE", "--data-format=LEI16@22050"]


class EspeakTTS(_CliTTS):
    name = "espeak"
    binary = "espeak-ng"

    def command(self, voice, out, text_file):
        return ["espeak-ng", "-v", voice, "-s", "155", "-f", str(text_file), "-w", str(out)]


class NoTTS:
    name = "none"

    def available(self) -> bool:
        return False

    def synthesize(self, text: str, language: str) -> bytes:
        raise SynthesisError("speech output disabled")


def build_tts(settings: Settings) -> TextToSpeech:
    cfg = settings.speech.tts
    backend = cfg.backend
    if backend == "auto":
        backend = "say" if platform.system() == "Darwin" else "espeak"
    if backend == "say":
        return SayTTS(cfg.voices.get("say", {}), cfg.timeout_s)
    if backend == "espeak":
        return EspeakTTS(cfg.voices.get("espeak", {}), cfg.timeout_s)
    return NoTTS()
