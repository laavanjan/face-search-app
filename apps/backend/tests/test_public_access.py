"""Admin password sign-in and the public "find yourself" search."""
import time
from unittest.mock import patch

import pytest

from app.config import get_settings
from app.routes import public as public_routes
from app.services import passwords
from tests.conftest import OPERATOR, REVIEWER
from tests.fixtures.synthetic_faces import synthetic_face, synthetic_png

PASSWORD = "correct horse battery 7"


@pytest.fixture
def admin_login(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "admin_username", "admin")
    monkeypatch.setattr(s, "admin_password_hash", passwords.hash_password(PASSWORD))


@pytest.fixture
def public_on(monkeypatch):
    monkeypatch.setattr(get_settings(), "public_search_enabled", True)


def _approved(client, seed: int) -> str:
    with patch("app.services.face_engine.analyze", return_value=[synthetic_face(seed)]):
        pid = client.post("/upload", files={"file": ("p.png", synthetic_png(), "image/png")},
                          data={"consent": "true"}, headers=OPERATOR).json()["photo_id"]
    r = client.post(f"/review/photos/{pid}", json={"decision": "approve", "reason": "consent on file"}, headers=REVIEWER)
    assert r.status_code == 200, r.text
    return pid


def _public_search(client, faces, consent="true"):
    with patch("app.services.face_engine.analyze", return_value=faces):
        return client.post("/public/search", files={"file": ("q.png", synthetic_png(), "image/png")},
                           data={"consent": consent})


# --- password sign-in ---------------------------------------------------------------


def test_password_hash_roundtrip():
    h = passwords.hash_password("s3cret-pass-word")
    assert "$" not in h and "=" not in h  # safe inside a docker env_file
    assert passwords.verify_password("s3cret-pass-word", h)
    assert not passwords.verify_password("other", h)
    assert not passwords.verify_password("x", "garbage")


def test_login_gives_an_owner_session(client, admin_login):
    r = client.post("/auth/login", json={"username": "admin", "password": PASSWORD})
    assert r.status_code == 200
    auth = {"Authorization": f"Bearer {r.json()['token']}"}
    me = client.get("/auth/me", headers=auth).json()
    assert me["roles"] == ["owner"] and "photos:write" in me["permissions"] and "photos:delete" in me["permissions"]
    assert client.get("/gallery", headers=auth).status_code == 200
    assert client.post("/auth/logout", headers=auth).status_code == 200
    assert client.get("/auth/me", headers=auth).status_code == 401  # session revoked


def test_wrong_credentials_and_lockout(client, admin_login):
    assert client.post("/auth/login", json={"username": "admin", "password": "nope"}).status_code == 401
    assert client.post("/auth/login", json={"username": "someone", "password": PASSWORD}).status_code == 401
    codes = [client.post("/auth/login", json={"username": "admin", "password": "nope"}).status_code for _ in range(25)]
    assert 429 in codes  # guessing is locked out


def test_login_is_off_without_a_configured_password(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "admin_password_hash", "")
    assert client.post("/auth/login", json={"username": "admin", "password": "x"}).status_code == 401


# --- public search ------------------------------------------------------------------


def test_public_search_is_off_by_default(client):
    assert _public_search(client, [synthetic_face(10)]).status_code == 404


def test_public_search_finds_approved_photos_and_serves_signed_links(client, public_on):
    pid = _approved(client, 3001)
    r = _public_search(client, [synthetic_face(3001)])
    assert r.status_code == 200, r.text
    body = r.json()
    assert [m["photo_id"] for m in body["matches"]] == [pid]
    assert "not saved" in body["notice"]
    url = body["matches"][0]["url"]
    img = client.get(url)  # no sign-in needed, the link itself is the permission
    assert img.status_code == 200 and img.headers["content-type"].startswith("image/")
    # tampering, expiry and other photos are refused
    assert client.get(url.replace("t=", "t=0")).status_code == 403
    assert client.get(f"/public/photos/{pid}?e={int(time.time()) - 5}&t={public_routes._sign(pid, int(time.time()) - 5)}").status_code == 403
    other = "b" * 32 + ".png"
    exp = int(time.time()) + 100
    assert client.get(f"/public/photos/{other}?e={exp}&t={public_routes._sign(pid, exp)}").status_code == 403


def test_public_search_never_returns_unapproved_photos(client, public_on):
    with patch("app.services.face_engine.analyze", return_value=[synthetic_face(3002)]):
        client.post("/upload", files={"file": ("p.png", synthetic_png(), "image/png")}, data={"consent": "true"}, headers=OPERATOR)
    assert _public_search(client, [synthetic_face(3002)]).json()["matches"] == []


def test_public_search_needs_confirmation_and_exactly_one_face(client, public_on):
    assert _public_search(client, [synthetic_face(3003)], consent="false").status_code == 422
    assert _public_search(client, [synthetic_face(3003), synthetic_face(3004)]).status_code == 422
    assert _public_search(client, []).status_code == 422


def test_public_search_is_rate_limited(client, public_on, monkeypatch):
    monkeypatch.setattr(get_settings(), "public_search_per_10min", 2)
    codes = [_public_search(client, [synthetic_face(3005)]).status_code for _ in range(4)]
    assert codes[:2] == [200, 200] and codes[2:] == [429, 429]


def test_public_cannot_use_admin_endpoints(client, public_on):
    for path in ("/gallery", "/review/photos", "/admin/controls"):
        assert client.get(path).status_code == 401
    assert client.post("/upload", files={"file": ("p.png", synthetic_png(), "image/png")}, data={"consent": "true"}).status_code == 401
