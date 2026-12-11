"""Synthetic test data: flat-colour images and random embeddings, no real people.

Random unit vectors in 512-d are near-orthogonal, so different seeds model
"different people" and equal seeds "the same person".
"""
from __future__ import annotations

import io

import numpy as np
from PIL import Image

from app.services import face_engine

DIM = 512


def synthetic_png(w: int = 200, h: int = 200, color=(200, 180, 160)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (w, h), color=color).save(buf, format="PNG")
    return buf.getvalue()


def synthetic_jpeg_with_exif(w: int = 200, h: int = 200) -> bytes:
    """JPEG carrying camera EXIF, to prove the pipeline strips metadata."""
    img = Image.new("RGB", (w, h), color=(90, 120, 150))
    exif = Image.Exif()
    exif[0x010F] = "SyntheticCam"  # Make
    exif[0x0110] = "Model-X"  # Model
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif.tobytes())
    return buf.getvalue()


def synthetic_embedding(seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    v = rng.standard_normal(DIM).astype(np.float32)
    return v / np.linalg.norm(v)


def synthetic_face(seed: int, bbox=(10, 10, 100, 100)) -> face_engine.DetectedFace:
    return face_engine.DetectedFace(bbox=bbox, det_score=0.98, embedding=synthetic_embedding(seed), quality=0.9)
