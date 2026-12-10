"""Short-lived sign-in sessions for the admin account.

A successful POST /auth/login issues a random token. Only its SHA-256 is kept,
in memory, so sessions end when the backend restarts or after SESSION_HOURS.
The token is then sent as a normal bearer token.
"""
from __future__ import annotations

import hashlib
import secrets
import threading
import time

_lock = threading.Lock()
_sessions: dict[str, tuple[object, float]] = {}  # sha256(token) -> (principal, expires_at)


def _h(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create(principal, hours: float) -> tuple[str, int]:
    token = secrets.token_urlsafe(32)
    ttl = int(hours * 3600)
    with _lock:
        now = time.time()
        for k in [k for k, (_, exp) in _sessions.items() if exp < now]:
            del _sessions[k]
        _sessions[_h(token)] = (principal, now + ttl)
    return token, ttl


def lookup(token: str):
    with _lock:
        item = _sessions.get(_h(token))
        if not item:
            return None
        principal, exp = item
        if exp < time.time():
            del _sessions[_h(token)]
            return None
        return principal


def revoke(token: str) -> None:
    with _lock:
        _sessions.pop(_h(token), None)


def reset_for_tests() -> None:
    with _lock:
        _sessions.clear()
