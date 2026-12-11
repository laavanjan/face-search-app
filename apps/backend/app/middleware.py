"""Deny-by-default authentication gate and a global rate limit.

Every request needs the admin unless its (method, path) is in PUBLIC_ROUTES.
"""
from __future__ import annotations

import re

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.config import get_settings
from app.security import optional_principal
from app.services import ratelimit

PUBLIC_ROUTES: tuple[tuple[str, re.Pattern], ...] = tuple(
    (m, re.compile(p))
    for m, p in [
        ("GET", r"^/$"),
        ("GET", r"^/health$"),
        ("GET", r"^/(docs|redoc|openapi\.json)$"),
        ("POST", r"^/auth/login$"),                                       # lockout on failures
        ("POST", r"^/public/search$"),                                    # rate limited
        ("GET", r"^/public/photos/[0-9a-f]{32}\.(jpg|jpeg|png|webp)$"),   # signed, short-lived links
        ("GET", r"^/public/library$"),                                    # read-only library view
        ("GET", r"^/public/demo(/sample-[0-9]{1,2})?$"),                  # bundled demo photos
        ("POST", r"^/public/demo/sample-[0-9]{1,2}/search$"),             # rate limited
    ]
)


def is_public(method: str, path: str) -> bool:
    if method == "OPTIONS":  # CORS preflight carries no credentials
        return True
    return any(m == method and p.match(path) for m, p in PUBLIC_ROUTES)


class AuthGateMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if is_public(request.method, request.url.path):
            return await call_next(request)
        key = ratelimit.client_key(request)
        if ratelimit.exceeded("auth", key, ratelimit.AUTH_FAILURE_LIMIT):  # key-guessing lockout
            return JSONResponse({"detail": "Too many failed authentication attempts; try again later."},
                                status_code=429, headers={"Retry-After": str(ratelimit.WINDOW_SECONDS)})
        if optional_principal(request) is None:
            if request.headers.get("authorization") or request.headers.get("x-api-key"):
                ratelimit.hit("auth", key)
            return JSONResponse({"detail": "Authentication required"}, status_code=401,
                                headers={"WWW-Authenticate": "Bearer"})
        return await call_next(request)


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        limit = get_settings().rate_limit_per_minute
        if limit > 0:
            key = ratelimit.client_key(request)
            if not ratelimit.allow("global", key, limit, window=60):
                return JSONResponse({"detail": "Too many requests; slow down."}, status_code=429,
                                    headers={"Retry-After": "60"})
        return await call_next(request)
