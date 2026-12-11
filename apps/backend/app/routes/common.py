from typing import Annotated

from fastapi import HTTPException, Path, UploadFile

from app.services.resilience import DeadlineExceeded, is_transient

ALLOWED = {"image/jpeg", "image/png", "image/webp"}

# Path parameters are validated before any handler runs.
PhotoId = Annotated[str, Path(pattern=r"^[0-9a-f]{32}\.(jpg|jpeg|png|webp)$")]
MAX_BYTES = 15 * 1024 * 1024


async def read_image(file: UploadFile) -> bytes:
    if file.content_type not in ALLOWED:
        raise HTTPException(415, f"Unsupported type {file.content_type}")
    data = await file.read()
    if not data:
        raise HTTPException(400, "Empty file")
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "Max 15MB per photo")
    return data


def pipeline_error(e: Exception, no_face_msg: str) -> HTTPException:
    if isinstance(e, DeadlineExceeded):
        return HTTPException(504, "Face analysis timed out; please retry.")
    if is_transient(e):
        return HTTPException(503, "A backing service is temporarily unavailable; please retry.")
    if isinstance(e, ImportError):
        return HTTPException(503, "Face analysis model is not installed on this server.")
    if isinstance(e, ValueError):
        msg = str(e)
        if msg == "no_face_detected":
            return HTTPException(422, no_face_msg)
        if msg == "invalid_image":
            return HTTPException(400, "File is not a readable image")
    raise e
