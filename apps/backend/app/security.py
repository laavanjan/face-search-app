"""Admin authentication. Searching is public; adding and deleting photos needs the admin."""
from __future__ import annotations

import hashlib
import hmac
import logging
from dataclasses import dataclass
from functools import lru_cache

from fastapi import HTTPException, Request

from app.config import get_settings

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Principal:
    name: str


@dataclass(frozen=True)
class _KeyEntry:
    principal: Principal
    token: str  # raw token, or "sha256:<hex>"

    def matches(self, presented: str) -> bool:
        if self.token.startswith("sha256:"):
            digest = hashlib.sha256(presented.encode()).hexdigest()
            return hmac.compare_digest(digest, self.token[7:].lower())
        return hmac.compare_digest(presented, self.token)


@lru_cache
def _key_entries(raw: str, environment: str) -> tuple[_KeyEntry, ...]:
    entries = []
    for item in (p.strip() for p in raw.split(",")):
        if not item:
            continue
        parts = item.split(":", 2)
        if len(parts) != 3 or not all(parts) or parts[1] != "owner":
            log.error("Ignoring API_KEYS entry (expected name:owner:token).")
            continue
        name, _, token = parts
        if environment == "production" and not token.startswith("sha256:"):
            log.error("Ignoring API_KEYS entry with a raw token: production requires sha256:<hex>.")
            continue
        entries.append(_KeyEntry(Principal(name), token))
    return tuple(entries)


def _presented_token(request: Request) -> str | None:
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip() or None
    return request.headers.get("x-api-key") or None


def optional_principal(request: Request) -> Principal | None:
    token = _presented_token(request)
    if not token:
        return None
    s = get_settings()
    for e in _key_entries(s.api_keys, s.environment):
        if e.matches(token):
            return e.principal
    from app.services import sessions

    return sessions.lookup(token)  # a password sign-in session


def current_principal(request: Request) -> Principal:
    from app.services import ratelimit

    key = ratelimit.client_key(request)
    ratelimit.check("auth", key, ratelimit.AUTH_FAILURE_LIMIT)  # key-guessing lockout
    p = optional_principal(request)
    if p is None:
        if _presented_token(request):
            ratelimit.hit("auth", key)
        raise HTTPException(401, "Authentication required", headers={"WWW-Authenticate": "Bearer"})
    return p
