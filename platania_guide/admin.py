"""Password-protected admin settings for the guide (for example, whether to show all answers).

The password is stored only as a salted PBKDF2-SHA256 hash in a small JSON file
(config: admin.path, default data/admin.json). Set it with scripts/set_admin_password.py.
Logging in returns a short-lived token kept in memory; settings are saved to the same file
and apply to every browser using this guide.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import threading
import time
from pathlib import Path

ITERATIONS = 240_000
TOKEN_TTL_S = 30 * 60
MAX_FAILURES = 5          # failed logins before a lockout
LOCKOUT_S = 60
DEFAULTS = {"show_all_answers": False}


def hash_password(password: str, salt: bytes | None = None, iterations: int = ITERATIONS) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return f"pbkdf2_sha256${iterations}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, iterations, salt, digest = stored.split("$")
        if scheme != "pbkdf2_sha256":
            return False
        check = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), int(iterations))
        return hmac.compare_digest(check.hex(), digest)
    except (ValueError, TypeError):
        return False


class AdminStore:
    def __init__(self, path: Path, clock=time.monotonic):
        self.path = path
        self.clock = clock
        self._lock = threading.Lock()
        self._tokens: dict[str, float] = {}
        self._failures = 0
        self._locked_until = 0.0

    # -- file ----------------------------------------------------------------
    def _read(self) -> dict:
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            return {}

    def _write(self, data: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        os.chmod(tmp, 0o600)  # the hash stays readable only by the guide's user
        tmp.replace(self.path)

    def password_set(self) -> bool:
        return bool(self._read().get("password_hash"))

    def set_password(self, password: str) -> None:
        with self._lock:
            data = self._read()
            data["password_hash"] = hash_password(password)
            self._write(data)
            self._tokens.clear()

    # -- sessions ------------------------------------------------------------
    def login(self, password: str) -> str | None:
        """A session token for the right password; None otherwise (with a lockout after repeated failures)."""
        with self._lock:
            now = self.clock()
            if now < self._locked_until:
                return None
            stored = self._read().get("password_hash")
            if stored and verify_password(password, stored):
                self._failures = 0
                token = secrets.token_urlsafe(32)
                self._tokens[token] = now + TOKEN_TTL_S
                return token
            self._failures += 1
            if self._failures >= MAX_FAILURES:
                self._locked_until, self._failures = now + LOCKOUT_S, 0
            return None

    def locked(self) -> bool:
        return self.clock() < self._locked_until

    def valid(self, token: str | None) -> bool:
        with self._lock:
            now = self.clock()
            self._tokens = {k: v for k, v in self._tokens.items() if v > now}
            return bool(token) and any(hmac.compare_digest(token, k) for k in self._tokens)

    # -- settings --------------------------------------------------------------
    def settings(self) -> dict:
        stored = self._read().get("settings", {})
        return {k: bool(stored.get(k, v)) for k, v in DEFAULTS.items()}

    def update(self, changes: dict) -> dict:
        with self._lock:
            data = self._read()
            current = {k: bool(data.get("settings", {}).get(k, v)) for k, v in DEFAULTS.items()}
            current.update({k: bool(v) for k, v in changes.items() if k in DEFAULTS})
            data["settings"] = current
            self._write(data)
            return current
