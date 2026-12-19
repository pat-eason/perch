"""Dashboard login: password hashing, signed session cookies, and login rate limiting."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import threading
import time
from collections import defaultdict, deque
from pathlib import Path

DEFAULT_USERNAME = "perchAdmin"
DEFAULT_PASSWORD = "perchPassword"
MIN_PASSWORD_LENGTH = 8

# scrypt cost: 16 MB of memory and well under a second on a Pi Zero 2 W.
_SCRYPT_N, _SCRYPT_R, _SCRYPT_P = 2**14, 8, 1


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    key = hashlib.scrypt(password.encode(), salt=salt, n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P, dklen=32)
    return f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${_b64(salt)}${_b64(key)}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, n, r, p, salt, key = stored.split("$")
        if algo != "scrypt":
            return False
        expected = _unb64(key)
        actual = hashlib.scrypt(
            password.encode(), salt=_unb64(salt), n=int(n), r=int(r), p=int(p), dklen=len(expected)
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


# -- users -------------------------------------------------------------------


def ensure_default_user(conn: sqlite3.Connection) -> None:
    """Create perchAdmin / perchPassword if there are no users yet."""
    if conn.execute("SELECT 1 FROM users LIMIT 1").fetchone() is None:
        conn.execute(
            "INSERT OR IGNORE INTO users (username, password_hash, must_change_password, updated_at)"
            " VALUES (?, ?, 1, ?)",
            (DEFAULT_USERNAME, hash_password(DEFAULT_PASSWORD), time.time()),
        )


def get_user(conn: sqlite3.Connection, username: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()


def set_password(conn: sqlite3.Connection, username: str, password: str, *, must_change: bool = False) -> None:
    conn.execute(
        "UPDATE users SET password_hash = ?, must_change_password = ?, updated_at = ? WHERE username = ?",
        (hash_password(password), int(must_change), time.time(), username),
    )


def reset_to_default(conn: sqlite3.Connection) -> None:
    """Remove all users and recreate the default login (for `perch reset-password`)."""
    conn.execute("DELETE FROM users")
    ensure_default_user(conn)


def session_version(user: sqlite3.Row) -> int:
    """Changes whenever the password changes, which signs out existing sessions."""
    return int(user["updated_at"] * 1000)


# -- sessions ----------------------------------------------------------------


def load_secret_key(data_dir: Path) -> bytes:
    """The key that signs session cookies, created on first run."""
    path = Path(data_dir) / "secret.key"
    try:
        return bytes.fromhex(path.read_text().strip())
    except (OSError, ValueError):
        key = secrets.token_bytes(32)
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(key.hex())
        return key


class SessionSigner:
    def __init__(self, key: bytes, max_age_s: float = 30 * 86400):
        self.key = key
        self.max_age_s = max_age_s

    def _mac(self, payload: str) -> str:
        return _b64(hmac.new(self.key, payload.encode(), hashlib.sha256).digest())

    def sign(self, username: str, version: int, now: float | None = None) -> str:
        expires = (now or time.time()) + self.max_age_s
        payload = _b64(json.dumps({"u": username, "v": version, "exp": expires}).encode())
        return f"{payload}.{self._mac(payload)}"

    def verify(self, token: str | None, now: float | None = None) -> tuple[str, int] | None:
        if not token or "." not in token:
            return None
        payload, mac = token.rsplit(".", 1)
        if not hmac.compare_digest(mac, self._mac(payload)):
            return None
        try:
            data = json.loads(_unb64(payload))
            if data["exp"] < (now or time.time()):
                return None
            return str(data["u"]), int(data["v"])
        except (ValueError, KeyError, TypeError):
            return None


class LoginLimiter:
    """Allow a few failed logins per client, then make them wait."""

    def __init__(self, max_failures: int = 5, window_s: float = 300):
        self.max_failures = max_failures
        self.window_s = window_s
        self._failures: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _trim(self, key: str, now: float) -> deque[float]:
        q = self._failures[key]
        while q and q[0] <= now - self.window_s:
            q.popleft()
        return q

    def allowed(self, key: str, now: float | None = None) -> bool:
        with self._lock:
            return len(self._trim(key, now or time.time())) < self.max_failures

    def record_failure(self, key: str, now: float | None = None) -> None:
        now = now or time.time()
        with self._lock:
            self._trim(key, now).append(now)

    def reset(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)
