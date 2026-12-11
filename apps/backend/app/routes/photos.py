from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response

from app.routes.common import PhotoId
from app.security import current_principal
from app.services import storage, vector_store

router = APIRouter(dependencies=[Depends(current_principal)])


@router.get("/photos/{photo_id}")
def get_photo(photo_id: PhotoId):
    try:
        data = storage.load(photo_id)
    except FileNotFoundError as e:
        raise HTTPException(404, "Photo not found") from e
    ext = photo_id.rsplit(".", 1)[-1].lower()
    media = "image/jpeg" if ext in {"jpg", "jpeg"} else f"image/{ext}"
    return Response(content=data, media_type=media, headers={"Cache-Control": "private, no-store"})


@router.delete("/photos/{photo_id}")
def delete_photo(photo_id: PhotoId):
    """Remove the stored photo and every face vector derived from it."""
    vectors = vector_store.delete_by_photo_id(photo_id)
    removed = storage.delete(photo_id)
    if not vectors and not removed:
        raise HTTPException(404, "Photo not found")
    return {"photo_id": photo_id, "vectors_deleted": vectors, "file_deleted": removed}


@router.get("/gallery")
def gallery(limit: int = Query(100, ge=1, le=500)):
    items = [
        {
            "photo_id": g["photo_id"],
            "url": storage.public_url(g["photo_id"]),
            "indexed_at": g["indexed_at"],
            "face_count": len(g["faces"]),
            "quality": max((f["quality"] or 0) for f in g["faces"]),
        }
        for g in vector_store.photos(limit=limit)
    ]
    return {"count": len(items), "items": items}
