"""FastAPI application: browser UI, /health, /chat, /transcribe, /speak."""

from __future__ import annotations

import logging
import secrets
import threading
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from .catalog.repository import Catalog, SqliteCatalog
from .config import Settings, get_settings
from .guide import Guide
from .llm import IntentExtractor, build_extractor
from .routing import Router, build_router
from .schemas import ChatRequest, ChatResponse
from .speech.stt import SpeechToText, TranscriptionError, build_stt
from .speech.tts import SynthesisError, TextToSpeech, build_tts

log = logging.getLogger(__name__)
WEB_DIR = Path(__file__).parent / "web"


class SpeakRequest(BaseModel):
    response_id: str = Field(min_length=1, max_length=64)


class _SpeechCache:
    """Only replies produced by /chat can be spoken; keep the last few in memory."""

    def __init__(self, size: int = 64):
        self.size = size
        self._items: OrderedDict[str, tuple[str, str]] = OrderedDict()
        self._lock = threading.Lock()

    def put(self, text: str, lang: str) -> str:
        rid = secrets.token_hex(8)
        with self._lock:
            self._items[rid] = (text, lang)
            while len(self._items) > self.size:
                self._items.popitem(last=False)
        return rid

    def get(self, rid: str) -> tuple[str, str] | None:
        with self._lock:
            return self._items.get(rid)


def create_app(
    settings: Settings | None = None,
    catalog: Catalog | None = None,
    extractor: IntentExtractor | None = None,
    router: Router | None = None,
    stt: SpeechToText | None = None,
    tts: TextToSpeech | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    catalog = catalog or SqliteCatalog(settings.resolve_path(settings.catalog.path))

    def find_names(text: str) -> list[tuple[str, str]]:
        return [(m.alias, m.place.id) for m in catalog.find_by_name(text)]

    extractor = extractor or build_extractor(settings, find_names)
    router = router or build_router(settings)
    stt = stt or build_stt(settings)
    tts = tts or build_tts(settings)
    guide = Guide(settings, catalog, extractor, router)
    speech_cache = _SpeechCache()

    app = FastAPI(title="Camping Louisa local guide", docs_url=None, redoc_url=None)
    app.state.guide = guide

    @app.get("/health")
    def health() -> dict:
        llm_ok = extractor.available() if not hasattr(extractor, "primary") else extractor.primary.available()
        return {
            "status": "ok",
            "catalog": {"snapshot_date": catalog.snapshot_date(), "places": len(catalog.all_places())},
            "llm": {"backend": extractor.name, "available": llm_ok},
            "routing": {"backend": router.name, "available": router.available()},
            "stt": {"available": stt.available()},
            "tts": {"backend": getattr(tts, "name", "none"), "available": tts.available()},
            "center_verified": settings.region.center.verified,
            "origin_verified": settings.origin.default.verified,
        }

    @app.get("/api/config")
    def ui_config() -> dict:
        origins = [{"id": settings.origin.default.id, "name": settings.origin.default.name}]
        for p in sorted(catalog.all_places(), key=lambda p: p.name_en):
            if p.category in ("village", "beach", "attraction") and guide.eligible(p):
                origins.append({"id": p.id, "name": {"el": p.name_el, "en": p.name_en}})
        return {
            "guide": settings.guide.model_dump(),
            "languages": settings.languages.released,
            "default_language": settings.languages.default,
            "radius_km": settings.region.radius_km,
            "origins": origins,
            "voice_input": stt.available(),
            "voice_output": tts.available(),
        }

    @app.post("/chat", response_model=ChatResponse)
    def chat(req: ChatRequest) -> ChatResponse:
        resp = guide.chat(req)
        resp.id = speech_cache.put(resp.speech, resp.language)
        return resp

    @app.post("/transcribe")
    async def transcribe(audio: UploadFile = File(...), language: str = Form("auto")) -> dict:
        data = await audio.read(settings.server.max_audio_bytes + 1)
        if len(data) > settings.server.max_audio_bytes:
            raise HTTPException(413, "audio too large")
        if not data:
            raise HTTPException(400, "empty audio")
        lang = language if language in settings.languages.released else None
        try:
            result = await run_in_threadpool(stt.transcribe, data, lang)
        except TranscriptionError as exc:
            log.warning("transcription failed: %s", exc)
            raise HTTPException(503, "speech input unavailable") from exc
        finally:
            del data
        detected = result.language if result.language in settings.languages.released else None
        return {"text": result.text, "language": detected}

    @app.post("/speak")
    def speak(req: SpeakRequest) -> Response:
        item = speech_cache.get(req.response_id)
        if item is None:
            raise HTTPException(404, "unknown reply")
        text, lang = item
        try:
            audio = tts.synthesize(text, lang)
        except SynthesisError as exc:
            log.warning("synthesis failed: %s", exc)
            raise HTTPException(503, "speech output unavailable") from exc
        return Response(content=audio, media_type="audio/wav")

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(WEB_DIR / "index.html")

    app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")
    return app
