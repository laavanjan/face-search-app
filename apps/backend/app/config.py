from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    aws_region: str = ""
    s3_bucket_name: str = ""

    qdrant_url: str = ""
    qdrant_api_key: str = ""
    qdrant_collection: str = "faces"

    # Changing the model means every photo has to be uploaded again.
    face_model_name: str = "buffalo_l"
    face_det_size: int = 640
    min_face_size: int = 40
    min_det_score: float = 0.5

    local_photo_dir: str = "./data/photos"
    allowed_origins: str = "http://localhost:3000"

    # development | production. Production rejects raw API tokens (sha256 only).
    environment: Literal["development", "production"] = "development"

    # --- Admin (adding and deleting photos) ---
    # Sign in at /signin with this username and password.
    # Create the hash with:  python -m app.services.passwords
    admin_username: str = "admin"
    admin_password_hash: str = ""
    session_hours: float = 12
    # For scripts: comma-separated "name:owner:token" (or "name:owner:sha256:<hex>").
    api_keys: str = ""

    # --- Search (open to everyone, no account) ---
    public_search_enabled: bool = True
    public_search_threshold: float = 0.5
    public_search_max_results: int = 50

    # --- Abuse protection ---
    public_search_per_10min: int = 8
    public_search_per_day: int = 40
    rate_limit_per_minute: int = 300  # 0 disables
    # Behind a reverse proxy (Caddy) the client address is the first X-Forwarded-For entry.
    trust_proxy_headers: bool = False

    # Signs the short-lived photo links in search results. Must be set in production.
    data_encryption_key: str = ""

    # --- Timeouts and retries ---
    qdrant_timeout_seconds: float = 20.0
    aws_connect_timeout_seconds: float = 5.0
    aws_read_timeout_seconds: float = 20.0
    aws_max_attempts: int = 3
    remote_retry_attempts: int = 3
    inference_timeout_seconds: float = 60.0

    @property
    def use_s3(self) -> bool:
        return bool(self.s3_bucket_name and self.aws_access_key_id)

    @property
    def use_rekognition(self) -> bool:
        return bool(self.aws_access_key_id and self.aws_region)

    @property
    def photo_dir(self) -> Path:
        p = Path(self.local_photo_dir)
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
