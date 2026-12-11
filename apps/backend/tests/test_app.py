"""Upload, search, delete, sign-in and abuse protection."""
import io
import time
from unittest.mock import patch

import pytest
from PIL import Image

from app.config import get_settings
from app.main import app
from app.routes import public as public_routes
from app.services import passwords
from tests.conftest import OWNER
from tests.fixtures.synthetic_faces import synthetic_face, synthetic_jpeg_with_exif, synthetic_png

PASSWORD = "correct horse battery 7"


@pytest.fixture
def admin_login(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "admin_username", "admin")
    monkeypatch.setattr(s, "admin_password_hash", passwords.hash_password(PASSWORD))


def _upload(client, seed: int, data: bytes | None = None, ctype: str = "image/png") -> str:
    with patch("app.services.face_engine.analyze", return_value=[synthetic_face(seed)]):
        r = client.post("/upload", files={"file": ("p", data or synthetic_png(), ctype)}, headers=OWNER)
    assert r.status_code == 200, r.text
    return r.json()["photo_id"]


def _search(client, faces):
    with patch("app.services.face_engine.analyze", return_value=faces):
        return client.post("/public/search", files={"file": ("q.png", synthetic_png(), "image/png")})


# --- upload, search, delete ---------------------------------------------------------


def test_uploaded_photo_is_searchable_at_once_and_served_by_signed_link(client):
    pid = _upload(client, 1)
    r = _search(client, [synthetic_face(1)])
    assert [m["photo_id"] for m in r.json()["matches"]] == [pid]
    url = r.json()["matches"][0]["url"]
    img = client.get(url)  # no sign-in needed, the link itself is the permission
    assert img.status_code == 200 and img.headers["content-type"].startswith("image/")
    assert client.get(url.replace("t=", "t=0")).status_code == 403
    past = int(time.time()) - 5
    assert client.get(f"/public/photos/{pid}?e={past}&t={public_routes._sign(pid, past)}").status_code == 403


def test_search_with_several_faces_uses_the_largest(client):
    pid = _upload(client, 2)
    r = _search(client, [synthetic_face(3, bbox=(0, 0, 40, 40)), synthetic_face(2, bbox=(0, 0, 150, 150))])
    assert [m["photo_id"] for m in r.json()["matches"]] == [pid]


def test_library_is_visible_to_everyone_but_only_the_admin_can_change_it(client):
    pid = _upload(client, 9)
    items = client.get("/public/library").json()["items"]  # no sign-in
    assert pid in [i["photo_id"] for i in items]
    mine = next(i for i in items if i["photo_id"] == pid)
    assert client.get(mine["url"]).status_code == 200
    assert set(mine) == {"photo_id", "url", "indexed_at", "face_count"}  # no embeddings or scores
    assert client.delete(f"/photos/{pid}").status_code == 401
    assert client.post("/upload", files={"file": ("p", synthetic_png(), "image/png")}).status_code == 401


def test_delete_removes_photo_from_search_and_library(client):
    pid = _upload(client, 4)
    assert pid in [i["photo_id"] for i in client.get("/public/library").json()["items"]]
    assert client.delete(f"/photos/{pid}", headers=OWNER).status_code == 200
    assert _search(client, [synthetic_face(4)]).json()["matches"] == []
    assert pid not in [i["photo_id"] for i in client.get("/public/library").json()["items"]]
    assert client.get(f"/photos/{pid}", headers=OWNER).status_code == 404
    assert client.delete(f"/photos/{pid}", headers=OWNER).status_code == 404


def test_metadata_is_stripped(client):
    pid = _upload(client, 5, synthetic_jpeg_with_exif(), "image/jpeg")
    stored = client.get(f"/photos/{pid}", headers=OWNER).content
    assert not Image.open(io.BytesIO(stored)).getexif()


# --- bad input ----------------------------------------------------------------------


@pytest.mark.parametrize("data,ctype,code", [(b"hello", "text/plain", 415), (b"", "image/png", 400), (b"nope", "image/png", 400)])
def test_upload_rejects_bad_files(client, data, ctype, code):
    assert client.post("/upload", files={"file": ("x", data, ctype)}, headers=OWNER).status_code == code


def test_no_face_is_a_422(client):
    assert _search(client, []).status_code == 422


# --- demo samples -------------------------------------------------------------------


def test_demo_search_uses_only_bundled_photos(client, monkeypatch, tmp_path):
    (tmp_path / "sample-1.jpg").write_bytes(synthetic_png())
    monkeypatch.setattr(public_routes, "DEMO_DIR", tmp_path)
    pid = _upload(client, 6)
    assert client.get("/public/demo").json() == {"samples": ["sample-1"]}
    assert client.get("/public/demo/sample-1").content == synthetic_png()
    with patch("app.services.face_engine.analyze", return_value=[synthetic_face(6)]):
        r = client.post("/public/demo/sample-1/search")
    assert [m["photo_id"] for m in r.json()["matches"]] == [pid]
    assert client.post("/public/demo/sample-2/search").status_code == 404


def test_search_can_be_switched_off(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "public_search_enabled", False)
    assert _search(client, [synthetic_face(7)]).status_code == 404
    assert client.get("/public/demo").status_code == 404
    assert client.get("/public/library").status_code == 404


def test_search_is_rate_limited(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "public_search_per_10min", 2)
    codes = [_search(client, [synthetic_face(8)]).status_code for _ in range(4)]
    assert codes == [200, 200, 429, 429]


# --- admin access -------------------------------------------------------------------


def test_everything_but_search_needs_the_admin(client):
    public = {"/", "/health", "/auth/login", "/public/search", "/public/photos/{photo_id}",
              "/public/demo", "/public/demo/{sample_id}", "/public/demo/{sample_id}/search", "/public/library"}
    checked = 0
    for route in app.routes:
        path = getattr(route, "path", "")
        if not hasattr(route, "methods") or path in public or path.startswith(("/docs", "/openapi", "/redoc")):
            continue
        for method in route.methods - {"HEAD", "OPTIONS"}:
            r = client.request(method, path.replace("{photo_id}", "a" * 32 + ".jpg"))
            assert r.status_code == 401, (method, path)
            checked += 1
    assert checked >= 5


def test_password_sign_in_and_out(client, admin_login):
    r = client.post("/auth/login", json={"username": "admin", "password": PASSWORD})
    auth = {"Authorization": f"Bearer {r.json()['token']}"}
    assert client.get("/auth/me", headers=auth).status_code == 200
    assert client.post("/auth/logout", headers=auth).status_code == 200
    assert client.get("/auth/me", headers=auth).status_code == 401


def test_password_guessing_is_locked_out(client, admin_login):
    codes = [client.post("/auth/login", json={"username": "admin", "password": "nope"}).status_code for _ in range(25)]
    assert codes[0] == 401 and 429 in codes


def test_health_hides_counts_from_visitors(client):
    assert client.get("/health").json()["indexed_faces"] is None
    assert client.get("/health", headers=OWNER).json()["indexed_faces"] >= 0
