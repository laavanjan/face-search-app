"""Open to everyone: search by face (upload a photo or pick a demo one) and browse the
library read-only. The query photo is never stored. Photos are served through short-lived
signed links. Searching is rate limited per client. Changing the library needs the admin.

Demo samples are the files in app/demo_samples/*.jpg; delete them to turn the demo off.
"""
import hmac
import time
from pathlib import Path as FsPath
from typing import Annotated

from fastapi import APIRouter, File, HTTPException, Path, Query, Request, UploadFile
from fastapi.responses import Response

from app.config import get_settings
from app.routes.common import PhotoId, pipeline_error, read_image
from app.services import crypto, pipeline, ratelimit, storage, vector_store

router = APIRouter()

LINK_SECONDS = 900  # a result link works for 15 minutes
DEMO_DIR = FsPath(__file__).resolve().parent.parent / "demo_samples"
SampleId = Annotated[str, Path(pattern=r"^sample-[0-9]{1,2}$")]


def _enabled() -> None:
    if not get_settings().public_search_enabled:
        raise HTTPException(404, "Public search is not switched on.")


def _sign(photo_id: str, exp: int) -> str:
    return crypto.mac("public-photo", f"{photo_id}.{exp}".encode())


def _link(photo_id: str) -> str:
    exp = int(time.time()) + LINK_SECONDS
    return f"/public/photos/{photo_id}?e={exp}&t={_sign(photo_id, exp)}"


@router.post("/public/search")
async def public_search(request: Request, file: UploadFile = File(...)):
    _enabled()
    _throttle(request)
    return _find(await read_image(file))


@router.get("/public/library")
def public_library(limit: int = Query(200, ge=1, le=500)):
    """Every photo in the library, newest first. Read-only."""
    _enabled()
    items = [
        {"photo_id": g["photo_id"], "url": _link(g["photo_id"]), "indexed_at": g["indexed_at"], "face_count": len(g["faces"])}
        for g in vector_store.photos(limit=limit)
    ]
    return {"count": len(items), "items": items}


@router.get("/public/demo")
def demo_samples():
    _enabled()
    return {"samples": sorted(p.stem for p in DEMO_DIR.glob("sample-*.jpg"))}


@router.get("/public/demo/{sample_id}")
def demo_sample(sample_id: SampleId):
    _enabled()
    return Response(content=_sample(sample_id), media_type="image/jpeg", headers={"Cache-Control": "public, max-age=3600"})


@router.post("/public/demo/{sample_id}/search")
def demo_search(request: Request, sample_id: SampleId):
    _enabled()
    _throttle(request)
    return _find(_sample(sample_id))


def _sample(sample_id: str) -> bytes:
    try:
        return (DEMO_DIR / f"{sample_id}.jpg").read_bytes()
    except FileNotFoundError as err:
        raise HTTPException(404, "Sample not found") from err


def _throttle(request: Request) -> None:
    s = get_settings()
    key = ratelimit.client_key(request)
    if not (
        ratelimit.allow("public10", key, s.public_search_per_10min, 600)
        and ratelimit.allow("publicday", key, s.public_search_per_day, 86400)
    ):
        raise HTTPException(429, "You have searched a lot recently. Please try again later.", headers={"Retry-After": "600"})


def _find(data: bytes) -> dict:
    """With several faces in the query photo, the largest one is searched for."""
    s = get_settings()
    try:
        _faces, hits = pipeline.search(data, limit=s.public_search_max_results, threshold=s.public_search_threshold)
    except Exception as e:  # noqa: BLE001
        raise pipeline_error(e, "No face found in the photo. Use a clear, front-facing photo.") from e

    best: dict[str, float] = {}
    for h in hits:
        pid = (h.payload or {}).get("photo_id")
        if pid:
            best[pid] = max(best.get(pid, 0.0), float(h.score))
    matches = [
        {"photo_id": pid, "url": _link(pid), "score": round(score, 4)}
        for pid, score in sorted(best.items(), key=lambda kv: -kv[1])
    ]
    return {"matches": matches}


@router.get("/public/photos/{photo_id}")
def public_photo(photo_id: PhotoId, e: int = Query(...), t: str = Query(..., max_length=128)):
    _enabled()
    if e < time.time() or not hmac.compare_digest(t, _sign(photo_id, e)):
        raise HTTPException(403, "This link has expired. Search again.")
    if not vector_store.faces_for_photo(photo_id):
        raise HTTPException(404, "Photo not found")
    try:
        data = storage.load(photo_id)
    except FileNotFoundError as err:
        raise HTTPException(404, "Photo not found") from err
    ext = photo_id.rsplit(".", 1)[-1].lower()
    media = "image/jpeg" if ext in {"jpg", "jpeg"} else f"image/{ext}"
    return Response(content=data, media_type=media, headers={"Cache-Control": "private, max-age=600"})
