from typing import Optional

from pydantic import BaseModel


class BoundingBox(BaseModel):
    x: int
    y: int
    w: int
    h: int


class FaceRecord(BaseModel):
    face_id: str
    photo_id: str
    bbox: BoundingBox
    det_score: float
    quality: float


class UploadResponse(BaseModel):
    photo_id: str
    url: str
    faces: list[FaceRecord]
    message: str


class HealthResponse(BaseModel):
    status: str
    detector: str
    model: str
    storage: str
    vector_store: str
    public_search_enabled: bool
    indexed_faces: Optional[int] = None  # admin only
