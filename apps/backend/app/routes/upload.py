from fastapi import APIRouter, Depends, File, UploadFile

from app.models.schemas import UploadResponse
from app.routes.common import pipeline_error, read_image
from app.security import current_principal
from app.services import pipeline

router = APIRouter()


@router.post("/upload", response_model=UploadResponse, dependencies=[Depends(current_principal)])
async def upload(file: UploadFile = File(...)):
    data = await read_image(file)
    try:
        photo_id, url, faces = pipeline.ingest(data)
    except Exception as e:  # noqa: BLE001
        raise pipeline_error(e, "No face detected in this photo") from e
    return UploadResponse(photo_id=photo_id, url=url, faces=faces, message=f"Indexed {len(faces)} face(s)")
