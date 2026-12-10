"""Public "find yourself" search: no account needed (PUBLIC_SEARCH_ENABLED=true).

What keeps this narrow:
- off unless the owner turns it on;
- one clearly visible face in the query photo (so a group photo cannot be used to
  look up a bystander);
- the person must confirm the photo is of themselves;
- per-client rate limits (a few searches per 10 minutes and per day) plus the daily
  compute budget and the global limiter;
- a higher similarity bar than the admin search, and only approved, undisputed photos;
- the query photo is analysed in memory and never stored; the audit log keeps counts only;
- photos are served through short-lived signed links, never a public listing.
"""
import hmac
import time
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response

from app.config import get_settings
from app.routes.common import PhotoId, pipeline_error, read_image
from app.security import Principal
from app.services import audit, controls, crypto, explain, pipeline, privacy, ratelimit, storage, vector_store

router = APIRouter()

PUBLIC = Principal("public", ("public",), frozenset({"photos:search"}))
LINK_SECONDS = 900  # a result link works for 15 minutes


def _enabled() -> None:
    if not get_settings().public_search_enabled:
        raise HTTPException(404, "Public search is not switched on.")


def _sign(photo_id: str, exp: int) -> str:
    return crypto.mac("public-photo", f"{photo_id}.{exp}".encode())


def _link(photo_id: str) -> str:
    exp = int(time.time()) + LINK_SECONDS
    return f"/public/photos/{photo_id}?e={exp}&t={_sign(photo_id, exp)}"


@router.post("/public/search")
async def public_search(
    request: Request,
    file: UploadFile = File(...),
    consent: bool = Form(False),
):
    _enabled()
    s = get_settings()
    key = ratelimit.client_key(request)
    if not (
        ratelimit.allow("public10", key, s.public_search_per_10min, 600)
        and ratelimit.allow("publicday", key, s.public_search_per_day, 86400)
    ):
        raise HTTPException(429, "You have searched a lot recently. Please try again later.", headers={"Retry-After": "600"})
    controls.ensure_allowed("search")
    data = await read_image(file)
    privacy.require_lawful_basis(consent, PUBLIC, "public_search")
    threshold = max(s.public_search_threshold, s.search_min_threshold)
    try:
        faces, hits, _clean, _ext = pipeline.search(data, limit=s.search_max_limit, threshold=threshold)
    except Exception as e:  # noqa: BLE001
        raise pipeline_error(e, "No face found in your photo. Use a clear, front-facing photo.") from e
    if len(faces) != 1:
        raise HTTPException(422, f"Use a photo with only your face in it (found {len(faces)} faces).")

    best: dict[str, object] = {}
    for h in hits:
        pid = (h.payload or {}).get("photo_id")
        if pid and (pid not in best or h.score > best[pid].score):
            best[pid] = h
    matches = []
    for pid, h in sorted(best.items(), key=lambda kv: -kv[1].score):
        stored = vector_store.faces_for_photo(pid)
        if not stored or any(f.get("review_status") != vector_store.APPROVED for f in stored):
            continue  # deleted, pending or under appeal since indexing
        band = explain.confidence_band(float(h.score), threshold)
        matches.append({"photo_id": pid, "url": _link(pid), "score": round(float(h.score), 4), "confidence_band": band})
    audit.record(PUBLIC, "search.public", None, decision="completed",
                 evidence={"threshold_applied": threshold, "query_faces": 1, "matches": len(matches)})
    return {
        "status": "completed",
        "threshold_applied": threshold,
        "matches": matches,
        "limitations": explain.CAVEATS,
        "notice": "Your photo was used for this search only and was not saved.",
    }


@router.get("/public/photos/{photo_id}")
def public_photo(photo_id: PhotoId, e: int = Query(...), t: str = Query(..., max_length=128)):
    _enabled()
    if e < time.time() or not hmac.compare_digest(t, _sign(photo_id, e)):
        raise HTTPException(403, "This link has expired. Search again.")
    stored = vector_store.faces_for_photo(photo_id)
    if not stored or any(f.get("review_status") != vector_store.APPROVED for f in stored):
        raise HTTPException(404, "Photo not found")
    try:
        data = storage.load(photo_id)
    except FileNotFoundError as err:
        raise HTTPException(404, "Photo not found") from err
    ext = photo_id.rsplit(".", 1)[-1].lower()
    media = "image/jpeg" if ext in {"jpg", "jpeg"} else f"image/{ext}"
    return Response(content=data, media_type=media, headers={"Cache-Control": "private, max-age=600"})
