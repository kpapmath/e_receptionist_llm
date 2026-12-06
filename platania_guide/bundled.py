"""Services the installed desktop app runs itself: model downloads and llama-server.

A source checkout runs llama-server with scripts/run_llama_server.sh. An installed app (built by
packaging/build.py) ships the llama-server binary and config/bundle.json, which lists the model
files and where to download them. On start the desktop app:

1. downloads missing model files into the data folder (resumable; skipped with
   PLATANIA_GUIDE_NO_DOWNLOAD=1, for example when the files were copied there by hand);
2. starts llama-server on the configured address, unless something already answers there;
3. stops llama-server when the app closes.

Until the model is ready the guide answers with its built-in keyword extractor.
"""

from __future__ import annotations

import json
import logging
import os
import platform
import subprocess
import sys
import threading
import time
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from .config import DATA_ROOT, PROJECT_ROOT, Settings, resolve

log = logging.getLogger(__name__)

MANIFEST = PROJECT_ROOT / "config" / "bundle.json"
EXE = ".exe" if sys.platform == "win32" else ""
# Windows: run console programs without opening a console window.
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def manifest() -> dict | None:
    try:
        return json.loads(MANIFEST.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def download(url: str, dest: Path, client: httpx.Client | None = None, chunk: int = 1 << 20) -> bool:
    """Download `url` to `dest`, resuming a previous `<dest>.part`. Returns False on failure."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=httpx.Timeout(30, read=120))
    try:
        have = part.stat().st_size if part.exists() else 0
        headers = {"Range": f"bytes={have}-"} if have else {}
        with client.stream("GET", url, headers=headers) as r:
            if r.status_code == 416:  # the part file is already complete
                part.replace(dest)
                return True
            r.raise_for_status()
            if have and r.status_code != 206:  # server ignored the range: start again
                have = 0
            total = have + int(r.headers.get("content-length") or 0)
            log.info("downloading %s (%.0f MB, %.0f MB already here)", dest.name, total / 1e6, have / 1e6)
            next_report = time.monotonic() + 15
            with open(part, "ab" if have else "wb") as fh:
                for data in r.iter_bytes(chunk):
                    fh.write(data)
                    have += len(data)
                    if time.monotonic() >= next_report:
                        next_report = time.monotonic() + 15
                        log.info("downloading %s: %.0f%%", dest.name, 100 * have / total if total else 0)
        if total and have != total:
            log.warning("download of %s stopped at %d of %d bytes; it resumes on the next start",
                        dest.name, have, total)
            return False
        part.replace(dest)
        log.info("downloaded %s", dest)
        return True
    except (httpx.HTTPError, OSError) as exc:
        log.warning("download of %s failed (%s); it resumes on the next start", dest.name, exc)
        return False
    finally:
        if own:
            client.close()


def llama_command(binary: Path, model: Path, base_url: str) -> list[str]:
    """The same options as scripts/run_llama_server.sh (--jinja is needed for the JSON-schema replies)."""
    u = urlsplit(base_url)
    default_ngl = "99" if sys.platform == "darwin" and platform.machine() == "arm64" else "0"  # Metal
    cmd = [str(binary), "-m", str(model), "--host", u.hostname or "127.0.0.1", "--port", str(u.port or 8080),
           "--ctx-size", os.environ.get("CTX", "4096"), "--n-gpu-layers", os.environ.get("NGL", default_ngl),
           "--jinja", "--parallel", "1", "--no-webui"]
    # Without --threads llama.cpp uses the physical cores, which is faster than every SMT thread.
    return cmd + (["--threads", os.environ["THREADS"]] if os.environ.get("THREADS") else [])


class BundledServices:
    def __init__(self, settings: Settings, info: dict):
        self.settings = settings
        self.info = info
        self.proc: subprocess.Popen | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="bundled-services", daemon=True)
        self._thread.start()

    def _answering(self) -> bool:
        try:
            return httpx.get(f"{self.settings.llm.base_url}/health", timeout=2).status_code == 200
        except httpx.HTTPError:
            return False

    def _run(self) -> None:
        models = self.info.get("models", [])  # [{"path": relative path, "url": ...}], the language model first
        if os.environ.get("PLATANIA_GUIDE_NO_DOWNLOAD") != "1":
            for m in models:
                if self._stop.is_set():
                    return
                if not resolve(m["path"]).exists():
                    download(m["url"], DATA_ROOT / m["path"])  # the data folder: the app may be read-only
        if self._stop.is_set() or self.settings.llm.backend != "llama_server":
            return
        if self._answering():
            log.info("language model already answering at %s", self.settings.llm.base_url)
            return
        binary = PROJECT_ROOT / "bin" / f"llama-server{EXE}"
        model = resolve(models[0]["path"]) if models else None
        if not binary.exists() or model is None or not model.exists():
            log.warning("language model not started (binary %s, model %s); using the keyword extractor",
                        "ok" if binary.exists() else "missing", model if model and model.exists() else "missing")
            return
        logfile = DATA_ROOT / "data" / "logs" / "llama-server.log"
        logfile.parent.mkdir(parents=True, exist_ok=True)
        cmd = llama_command(binary, model, self.settings.llm.base_url)
        log.info("starting llama-server: %s", " ".join(cmd))
        with open(logfile, "ab") as out:
            self.proc = subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                         creationflags=NO_WINDOW)
        if self._stop.is_set():
            self.stop()
            return
        self._warm_up()

    def _warm_up(self, timeout_s: float = 300) -> None:
        """Wait for the model to load, then ask one question so llama-server caches the long system prompt.

        On a CPU the first request spends most of its time on that prompt (about a minute on a 4-core
        desktop CPU), longer than the guide waits for the model; later requests reuse the cached prefix."""
        from .llm import LlamaServerExtractor

        deadline = time.monotonic() + timeout_s
        while not self._answering():
            if self._stop.is_set() or time.monotonic() > deadline or (self.proc and self.proc.poll() is not None):
                log.warning("llama-server did not become ready; see data/logs/llama-server.log")
                return
            time.sleep(1)
        started = time.monotonic()
        try:
            client = httpx.Client(base_url=self.settings.llm.base_url, timeout=timeout_s)
            LlamaServerExtractor(self.settings, client).extract("Which beaches are near the camp?", date.today())
            log.info("language model ready (warm-up %.0f s)", time.monotonic() - started)
        except Exception as exc:  # noqa: BLE001 (warm-up is best effort)
            log.warning("language model warm-up failed: %s", exc)

    def stop(self) -> None:
        self._stop.set()
        proc, self.proc = self.proc, None
        if proc is None or proc.poll() is not None:
            return
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
