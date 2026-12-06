"""FastAPI application: browser UI, /health, /chat, /transcribe, /speak."""

from __future__ import annotations

import logging
import secrets
import subprocess
import sys
import threading
from collections import OrderedDict
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from . import monitor, personalize
from .admin import AdminStore
from .i18n import t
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


class AdminLogin(BaseModel):
    password: str = Field(min_length=1, max_length=200)


class AdminSettings(BaseModel):
    show_all_answers: bool | None = None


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


def _request_due_catalog_refresh() -> None:
    """Ask the installed user timer's service to catch up without waiting for research."""
    try:
        if subprocess.run(
            ["systemctl", "--user", "is-enabled", "--quiet", "platania-catalog-refresh.timer"],
            timeout=2, stderr=subprocess.DEVNULL,
        ).returncode == 0:
            subprocess.run(
                ["systemctl", "--user", "--no-block", "start", "platania-catalog-refresh.service"],
                timeout=2, check=True, capture_output=True,
            )
    except (OSError, subprocess.SubprocessError) as exc:
        log.debug("Catalog refresh service unavailable: %s", exc)


def create_app(
    settings: Settings | None = None,
    catalog: Catalog | None = None,
    extractor: IntentExtractor | None = None,
    router: Router | None = None,
    stt: SpeechToText | None = None,
    tts: TextToSpeech | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    monitor.install(settings.monitoring.buffer,
                    settings.resolve_path(settings.monitoring.file) if settings.monitoring.file else None)
    use_local_catalog = catalog is None
    catalog = catalog or SqliteCatalog(settings.resolve_path(settings.catalog.path))

    def find_names(text: str) -> list[tuple[str, str]]:
        return [(m.alias, m.place.id) for m in catalog.find_by_name(text)]

    extractor = extractor or build_extractor(settings, find_names)
    router = router or build_router(settings)
    stt = stt or build_stt(settings)
    tts = tts or build_tts(settings)
    guide = Guide(settings, catalog, extractor, router)
    speech_cache = _SpeechCache()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if use_local_catalog and sys.platform == "linux":
            await run_in_threadpool(_request_due_catalog_refresh)
        yield

    app = FastAPI(title="Camping Louisa local guide", docs_url=None, redoc_url=None, lifespan=lifespan)
    app.state.guide = guide
    log.info("startup catalog=%s places=%d llm=%s routing=%s stt=%s tts=%s languages=%s",
             catalog.snapshot_date(), len(catalog.all_places()), extractor.name, router.name,
             stt.available(), getattr(tts, "name", "none"), ",".join(settings.languages.released))
    admin = AdminStore(settings.resolve_path(settings.admin.path))
    app.state.admin = admin

    def require_admin(authorization: str | None) -> None:
        token = (authorization or "").removeprefix("Bearer ").strip()
        if not admin.valid(token):
            raise HTTPException(401, "admin login required")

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
            "ui": {**admin.settings(), "idle_reset_minutes": settings.kiosk.idle_reset_minutes},
        }

    @app.get("/api/start")
    def start(lang: str = "en") -> dict:
        """Start-screen tiles: topics with the quick questions asked before answering."""
        lang = lang if lang in settings.languages.released else settings.languages.default
        return {"title": t(lang, "start_title"), "topics": personalize.start_topics(lang)}

    @app.post("/api/admin/login")
    def admin_login(body: AdminLogin) -> dict:
        if not admin.password_set():
            raise HTTPException(503, "admin password not set: run scripts/set_admin_password.py (installed app: --set-admin-password)")
        token = admin.login(body.password)
        log.info("admin login %s", "ok" if token else ("locked" if admin.locked() else "failed"))
        if token is None:
            raise HTTPException(429 if admin.locked() else 401,
                                "too many attempts, wait a minute" if admin.locked() else "wrong password")
        return {"token": token, "settings": admin.settings()}

    @app.get("/api/admin/settings")
    def admin_get(authorization: str | None = Header(default=None)) -> dict:
        require_admin(authorization)
        return admin.settings()

    @app.post("/api/admin/settings")
    def admin_set(body: AdminSettings, authorization: str | None = Header(default=None)) -> dict:
        require_admin(authorization)
        changes = body.model_dump(exclude_none=True)
        log.info("admin settings changed %s", changes)
        return admin.update(changes)

    @app.get("/api/admin/logs")
    def admin_logs(since: int = 0, level: str = "", limit: int = 500,
                   authorization: str | None = Header(default=None)) -> dict:
        """Monitoring log lines after sequence number `since` (admin only), for the live log view."""
        require_admin(authorization)
        buf = monitor.handler()
        items = buf.since(since, level or None, max(1, min(limit, 2000))) if buf else []
        return {"items": items, "last": buf.seq if buf else 0}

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

    @app.middleware("http")
    async def revalidate_ui(request, call_next):
        # Browsers must re-check the page, script and stylesheet on every load (cheap: unchanged
        # files answer 304 via ETag), so an updated guide is never hidden behind a cached copy.
        response = await call_next(request)
        if request.url.path == "/" or request.url.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-cache"
        return response

    @app.get("/_close_popup")
    def close_popup() -> Response:
        return Response("<!doctype html><title>…</title>", media_type="text/html")

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(WEB_DIR / "index.html")

    app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")
    # check_dir=False: the guide still starts before any photos have been added.
    app.mount("/photos", StaticFiles(directory=settings.resolve_path(settings.catalog.photos_dir), check_dir=False),
              name="photos")
    return app
