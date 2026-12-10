"""Username + password sign-in for the admin account."""
import hmac

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from app.config import get_settings
from app.security import ROLE_PERMISSIONS, Principal, _presented_token, current_principal
from app.services import audit, passwords, ratelimit, sessions

router = APIRouter()

# Checked when the username is wrong, so a wrong username takes as long as a wrong password.
_DUMMY = passwords.hash_password("not-a-real-password")


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=200)


@router.post("/auth/login", tags=["meta"])
def login(body: LoginRequest, request: Request):
    s = get_settings()
    key = ratelimit.client_key(request)
    ratelimit.check("auth", key, ratelimit.AUTH_FAILURE_LIMIT)  # lock out password guessing
    user_ok = hmac.compare_digest(body.username.encode(), s.admin_username.encode())
    stored = s.admin_password_hash if (user_ok and s.admin_password_hash) else _DUMMY
    pw_ok = passwords.verify_password(body.password, stored)
    if not (user_ok and pw_ok and s.admin_password_hash):
        ratelimit.hit("auth", key)
        raise HTTPException(401, "Wrong username or password.")
    principal = Principal(s.admin_username, ("owner",), ROLE_PERMISSIONS["owner"])
    token, ttl = sessions.create(principal, s.session_hours)
    audit.record(principal, "auth.login", None)
    return {"token": token, "expires_in": ttl, "name": principal.name}


@router.post("/auth/logout", tags=["meta"])
def logout(request: Request, _: Principal = Depends(current_principal)):
    token = _presented_token(request)
    if token:
        sessions.revoke(token)
    return {"ok": True}
