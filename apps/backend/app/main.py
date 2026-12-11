import logging
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.middleware import AuthGateMiddleware, RateLimitMiddleware
from app.models.schemas import HealthResponse
from app.routes import auth, photos, public, upload
from app.security import Principal, current_principal, optional_principal
from app.services import crypto, face_engine, storage, vector_store

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s :: %(message)s")
log = logging.getLogger(__name__)

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    crypto.check_key()
    if not (settings.api_keys or settings.admin_password_hash):
        log.warning("No ADMIN_PASSWORD_HASH or API_KEYS: nobody can add or delete photos.")
    try:
        face_engine._get_app()  # noqa: SLF001
    except Exception as e:  # noqa: BLE001
        log.warning("Face engine warm-up deferred: %s", type(e).__name__)
    yield


app = FastAPI(
    title="Face Search API",
    version="0.3.0",
    description="Upload photos, then find the ones a face appears in. InsightFace + Qdrant, optional AWS.",
    lifespan=lifespan,
)

# Middleware order (last added = outermost): CORS -> RateLimit -> AuthGate -> routes
app.add_middleware(AuthGateMiddleware)  # deny by default, see PUBLIC_ROUTES
app.add_middleware(RateLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins or ["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(upload.router, tags=["index"])
app.include_router(photos.router, tags=["photos"])
app.include_router(auth.router)
app.include_router(public.router, tags=["public"])


@app.get("/health", response_model=HealthResponse, tags=["meta"])
def health(p: Optional[Principal] = Depends(optional_principal)):
    detector = "insightface"
    if settings.use_rekognition:
        detector += "+rekognition"
    return HealthResponse(
        status="ok",
        detector=detector,
        model=settings.face_model_name,
        storage=storage.backend_name(),
        vector_store=vector_store.backend_name(),
        public_search_enabled=settings.public_search_enabled,
        indexed_faces=vector_store.count() if p else None,
    )


@app.get("/auth/me", tags=["meta"])
def whoami(p: Principal = Depends(current_principal)):
    return {"name": p.name}


@app.get("/", tags=["meta"])
def root():
    return {"name": "face-search-api", "docs": "/docs", "health": "/health"}


# AWS Lambda entrypoint (used by Mangum in deploy).
try:
    from mangum import Mangum

    handler = Mangum(app)
except Exception:  # noqa: BLE001
    handler = None
