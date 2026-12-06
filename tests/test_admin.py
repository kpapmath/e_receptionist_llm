"""Password-protected admin settings."""

import json

import pytest
from fastapi.testclient import TestClient

from platania_guide.admin import AdminStore, hash_password, verify_password
from platania_guide.app import create_app

from .test_llm_api import FakeSTT, FakeTTS


@pytest.fixture
def app_client(settings, catalog, router, guide, tmp_path):
    settings.admin.path = str(tmp_path / "admin.json")
    app = create_app(settings, catalog=catalog, extractor=guide.extractor, router=router, stt=FakeSTT(),
                     tts=FakeTTS())
    return TestClient(app), app.state.admin


def test_password_hash_roundtrip():
    stored = hash_password("correct horse", iterations=1000)
    assert stored.startswith("pbkdf2_sha256$1000$") and "correct horse" not in stored
    assert verify_password("correct horse", stored) and not verify_password("wrong", stored)


def test_default_is_latest_answer_only(app_client):
    client, _ = app_client
    assert client.get("/api/config").json()["ui"] == {"show_all_answers": False, "idle_reset_minutes": 3}


def test_login_needs_a_password_to_be_set(app_client):
    client, _ = app_client
    assert client.post("/api/admin/login", json={"password": "anything"}).status_code == 503


def test_admin_flow(app_client):
    client, admin = app_client
    admin.set_password("s3cret-pass")
    assert client.post("/api/admin/login", json={"password": "nope"}).status_code == 401
    assert client.post("/api/admin/settings", json={"show_all_answers": True}).status_code == 401
    token = client.post("/api/admin/login", json={"password": "s3cret-pass"}).json()["token"]
    auth = {"Authorization": f"Bearer {token}"}
    assert client.post("/api/admin/settings", json={"show_all_answers": True}, headers=auth).json() == {
        "show_all_answers": True}
    assert client.get("/api/config").json()["ui"]["show_all_answers"] is True
    saved = json.loads(admin.path.read_text())
    assert "s3cret-pass" not in admin.path.read_text() and saved["settings"]["show_all_answers"] is True
    assert client.get("/api/admin/settings", headers={"Authorization": "Bearer forged"}).status_code == 401


def test_lockout_after_repeated_failures(tmp_path):
    now = [0.0]
    store = AdminStore(tmp_path / "admin.json", clock=lambda: now[0])
    store.set_password("s3cret-pass")
    for _ in range(5):
        assert store.login("bad") is None
    assert store.locked() and store.login("s3cret-pass") is None  # locked even with the right password
    now[0] += 61
    assert store.login("s3cret-pass") is not None



def test_logs_need_admin_and_show_every_step(app_client, settings):
    client, admin = app_client
    assert client.get("/api/admin/logs").status_code == 401
    admin.set_password("s3cret-pass")
    token = client.post("/api/admin/login", json={"password": "s3cret-pass"}).json()["token"]
    auth = {"Authorization": f"Bearer {token}"}
    start = client.get("/api/admin/logs", headers=auth).json()["last"]
    client.post("/chat", json={"message": "Can you recommend a beach? my phone is 6900000000"})
    items = client.get(f"/api/admin/logs?since={start}", headers=auth).json()["items"]
    steps = [i for i in items if i["message"].startswith("step ")]
    assert [s["message"][:6] for s in steps][:1] == ["step 1"] and any(s["message"].startswith("step 5") for s in steps)
    assert len({s["rid"] for s in steps}) == 1 and steps[0]["rid"] != "-"   # one request id for the whole question
    assert not any("6900000000" in i["message"] for i in items)              # question text not logged by default
    errors = client.get(f"/api/admin/logs?since={start}&level=ERROR", headers=auth).json()["items"]
    assert all(e["level"] in ("ERROR", "CRITICAL") for e in errors)


def test_message_text_logged_only_when_enabled(settings, catalog, router, guide):
    from platania_guide import monitor
    from platania_guide.schemas import ChatRequest
    buf = monitor.install()
    settings.monitoring.include_messages = True
    guide.s = settings
    before = buf.seq
    guide.chat(ChatRequest(message="Recommend a beach please"))
    assert any("text='Recommend a beach please'" in r["message"] for r in buf.since(before))
