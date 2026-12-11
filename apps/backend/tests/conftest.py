"""Test environment: temporary photo store, in-memory Qdrant, one API key.
Env vars are set before `app` is imported so the cached Settings pick them up."""
import os
import tempfile

_tmp = tempfile.mkdtemp(prefix="face-search-tests-")
os.environ.update(
    {
        "API_KEYS": "me:owner:owner-token",
        "ADMIN_PASSWORD_HASH": "",
        "PUBLIC_SEARCH_ENABLED": "true",
        "RATE_LIMIT_PER_MINUTE": "100000",
        "DATA_ENCRYPTION_KEY": "test-only-key",
        "LOCAL_PHOTO_DIR": os.path.join(_tmp, "photos"),
        "QDRANT_URL": "",
        "AWS_ACCESS_KEY_ID": "",
        "AWS_REGION": "",
        "S3_BUCKET_NAME": "",
    }
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

OWNER = {"Authorization": "Bearer owner-token"}


@pytest.fixture(autouse=True)
def _reset_state():
    from app.services import ratelimit, sessions

    ratelimit.reset_for_tests()
    sessions.reset_for_tests()


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c
