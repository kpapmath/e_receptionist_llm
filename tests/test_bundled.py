"""Installed-app helpers: data-folder path lookup, resumable model downloads, llama-server options."""

from pathlib import Path

import httpx

from platania_guide import bundled, config


def test_data_folder_copy_wins_then_app_then_new_file(tmp_path, monkeypatch):
    app, data = tmp_path / "app", tmp_path / "data"
    (app / "config").mkdir(parents=True)
    (app / "config" / "settings.yaml").write_text("app")
    (app / "data").mkdir()
    (app / "data" / "catalog.sqlite").write_text("app")
    (data / "config").mkdir(parents=True)
    (data / "config" / "settings.yaml").write_text("override")
    monkeypatch.setattr(config, "PROJECT_ROOT", app)
    monkeypatch.setattr(config, "DATA_ROOT", data)
    assert config.resolve("config/settings.yaml") == data / "config" / "settings.yaml"
    assert config.resolve("data/catalog.sqlite") == app / "data" / "catalog.sqlite"
    assert config.resolve("data/admin.json") == data / "data" / "admin.json"  # new files: writable folder
    assert config.resolve(tmp_path / "abs.txt") == tmp_path / "abs.txt"


def _server(body: bytes, seen: list):
    def handler(request: httpx.Request) -> httpx.Response:
        rng = request.headers.get("range")
        seen.append(rng)
        if rng:
            start = int(rng.removeprefix("bytes=").rstrip("-"))
            if start >= len(body):
                return httpx.Response(416)
            return httpx.Response(206, content=body[start:], headers={"content-length": str(len(body) - start)})
        return httpx.Response(200, content=body, headers={"content-length": str(len(body))})
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_download_resumes_a_part_file(tmp_path):
    body, seen = b"0123456789" * 100, []
    dest = tmp_path / "models" / "llm" / "m.gguf"
    dest.parent.mkdir(parents=True)
    dest.with_name("m.gguf.part").write_bytes(body[:400])
    assert bundled.download("https://example.test/m.gguf", dest, client=_server(body, seen), chunk=64)
    assert dest.read_bytes() == body and seen == ["bytes=400-"]
    assert not dest.with_name("m.gguf.part").exists()


def test_download_fresh_and_failure(tmp_path):
    body, seen = b"x" * 300, []
    dest = tmp_path / "w.bin"
    assert bundled.download("https://example.test/w.bin", dest, client=_server(body, seen))
    assert dest.read_bytes() == body and seen == [None]

    broken = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(404)))
    assert not bundled.download("https://example.test/missing.bin", tmp_path / "missing.bin", client=broken)
    assert not (tmp_path / "missing.bin").exists()


def test_llama_command_uses_the_configured_address():
    cmd = bundled.llama_command(Path("/app/bin/llama-server"), Path("/d/m.gguf"), "http://127.0.0.1:8090")
    assert cmd[:3] == ["/app/bin/llama-server", "-m", "/d/m.gguf"]
    assert cmd[cmd.index("--port") + 1] == "8090" and "--jinja" in cmd and "--no-webui" in cmd
