from fastapi import APIRouter, Depends, HTTPException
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
