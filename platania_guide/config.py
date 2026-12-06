"""Runtime configuration loaded from YAML."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = PROJECT_ROOT / "config" / "settings.yaml"


class LatLon(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    verified: bool = False


class GuideConfig(BaseModel):
    id: str
    name: dict[str, str]
    area_label: dict[str, str]


class RegionConfig(BaseModel):
    center: LatLon
    radius_km: float = Field(gt=0)


class OriginPoint(LatLon):
    id: str
    name: dict[str, str]


class OriginConfig(BaseModel):
    default: OriginPoint


class LanguageConfig(BaseModel):
    released: list[str]
    planned: list[str] = []
    default: str = "en"
    route_locales: dict[str, str] = {}


class LLMConfig(BaseModel):
    backend: Literal["llama_server", "rules"] = "llama_server"
    base_url: str = "http://127.0.0.1:8080"
    model: str = "local"
    timeout_s: float = 30
    fallback_to_rules: bool = True


class RoutingConfig(BaseModel):
    backend: Literal["valhalla", "none"] = "valhalla"
    base_url: str = "http://127.0.0.1:8002"
    timeout_s: float = 10


class STTConfig(BaseModel):
    backend: Literal["whisper_cpp", "none"] = "whisper_cpp"
    binary: str = "whisper-cli"
    model: str = "models/whisper/ggml-base.bin"
    ffmpeg: str = "ffmpeg"
    timeout_s: float = 60


class TTSConfig(BaseModel):
    backend: Literal["auto", "say", "espeak", "none"] = "auto"
    timeout_s: float = 30
    voices: dict[str, dict[str, str]] = {}


class SpeechConfig(BaseModel):
    stt: STTConfig = STTConfig()
    tts: TTSConfig = TTSConfig()


class CatalogConfig(BaseModel):
    path: str = "data/catalog.sqlite"
    stale_after_days: dict[str, int] = {"price": 365, "hours": 180, "place": 730}


class ServerConfig(BaseModel):
    host: str = "127.0.0.1"
    port: int = 8000
    max_message_chars: int = 800
    max_audio_bytes: int = 8_000_000


class Settings(BaseModel):
    guide: GuideConfig
    region: RegionConfig
    origin: OriginConfig
    languages: LanguageConfig
    llm: LLMConfig = LLMConfig()
    routing: RoutingConfig = RoutingConfig()
    speech: SpeechConfig = SpeechConfig()
    catalog: CatalogConfig = CatalogConfig()
    server: ServerConfig = ServerConfig()

    @property
    def radius_m(self) -> float:
        return self.region.radius_km * 1000.0

    def resolve_path(self, value: str) -> Path:
        p = Path(value)
        return p if p.is_absolute() else PROJECT_ROOT / p


def load_settings(path: str | os.PathLike | None = None) -> Settings:
    cfg_path = Path(path or os.environ.get("PLATANIA_GUIDE_CONFIG") or DEFAULT_CONFIG)
    with open(cfg_path, encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    return Settings.model_validate(data)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return load_settings()
