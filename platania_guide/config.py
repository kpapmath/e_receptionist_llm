"""Runtime configuration loaded from YAML."""

from __future__ import annotations

import os
import sys
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field

from .catalog.beaches import BeachRules

APP_NAME = "Camping Louisa Guide"
# Read-only app files (code resources, shipped settings, catalog, photos, runtimes): the source checkout,
# or the unpacked bundle of an installed app (PyInstaller sets sys.frozen and sys._MEIPASS).
FROZEN = bool(getattr(sys, "frozen", False))
PROJECT_ROOT = Path(getattr(sys, "_MEIPASS", "")) if FROZEN else Path(__file__).resolve().parent.parent


def _user_data_dir() -> Path:
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / APP_NAME
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_NAME
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "camping-louisa-guide"


# Writable files (admin password, logs, desktop profile, downloaded models, local overrides). In a checkout
# this is the checkout itself; an installed app keeps them in the user's data folder.
# PLATANIA_GUIDE_DATA overrides both.
DATA_ROOT = Path(os.environ["PLATANIA_GUIDE_DATA"]) if os.environ.get("PLATANIA_GUIDE_DATA") else (
    _user_data_dir() if FROZEN else PROJECT_ROOT)
DEFAULT_CONFIG = PROJECT_ROOT / "config" / "settings.yaml"


def resolve(value: str | os.PathLike) -> Path:
    """A relative path: the data folder's copy if there is one, else the app's, else the data folder (new file)."""
    p = Path(value)
    if p.is_absolute():
        return p
    for base in (DATA_ROOT, PROJECT_ROOT):
        if (base / p).exists():
            return base / p
    return DATA_ROOT / p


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


class MonitoringConfig(BaseModel):
    buffer: int = Field(default=2000, ge=100, le=50000)  # log lines kept in memory for the admin panel
    file: str | None = "data/logs/guide.log"            # rotating log file (1 MB x 5); null = no file
    include_messages: bool = False                       # also log guests' question text (off for privacy)


class KioskConfig(BaseModel):
    idle_reset_minutes: float = Field(default=3, ge=0)  # 0 turns the automatic reset off


class AdminConfig(BaseModel):
    path: str = "data/admin.json"  # salted password hash + admin settings (see platania_guide/admin.py)


class CatalogConfig(BaseModel):
    path: str = "data/catalog.sqlite"
    photos_dir: str = "data/photos"  # images referenced by `photos:` in the catalog, served at /photos
    stale_after_days: dict[str, int] = {"price": 365, "hours": 180, "place": 730}


class ServerConfig(BaseModel):
    host: str = "127.0.0.1"
    port: int = 8000
    max_message_chars: int = 800
    max_audio_bytes: int = 8_000_000


class ReplyConfig(BaseModel):
    # About one minute of reading at ~200 words per minute, notes included.
    max_words: int = Field(default=180, ge=40)


class Settings(BaseModel):
    guide: GuideConfig
    region: RegionConfig
    origin: OriginConfig
    languages: LanguageConfig
    llm: LLMConfig = LLMConfig()
    routing: RoutingConfig = RoutingConfig()
    speech: SpeechConfig = SpeechConfig()
    catalog: CatalogConfig = CatalogConfig()
    beaches: BeachRules = BeachRules()
    admin: AdminConfig = AdminConfig()
    kiosk: KioskConfig = KioskConfig()
    monitoring: MonitoringConfig = MonitoringConfig()
    server: ServerConfig = ServerConfig()
    reply: ReplyConfig = ReplyConfig()

    @property
    def radius_m(self) -> float:
        return self.region.radius_km * 1000.0

    def resolve_path(self, value: str) -> Path:
        return resolve(value)


def load_settings(path: str | os.PathLike | None = None) -> Settings:
    cfg_path = Path(path or os.environ.get("PLATANIA_GUIDE_CONFIG") or resolve("config/settings.yaml"))
    with open(cfg_path, encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    return Settings.model_validate(data)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return load_settings()
