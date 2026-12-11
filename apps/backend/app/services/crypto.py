"""HMAC signing for the short-lived photo links, keyed by DATA_ENCRYPTION_KEY."""
from __future__ import annotations

import hashlib
import hmac
import logging
import secrets

from app.config import get_settings

log = logging.getLogger(__name__)

# No key is hard-coded. Without DATA_ENCRYPTION_KEY, development runs use a random
# per-process key (links stop working after a restart); production refuses to start.
_EPHEMERAL_KEY = secrets.token_urlsafe(32)


def check_key() -> None:
    s = get_settings()
    if s.data_encryption_key:
        return
    if s.environment == "production":
        raise RuntimeError("DATA_ENCRYPTION_KEY must be set when ENVIRONMENT=production")
    log.warning("DATA_ENCRYPTION_KEY is empty: using a random per-process development key.")


def mac(label: str, data: bytes) -> str:
    master = (get_settings().data_encryption_key or _EPHEMERAL_KEY).encode()
    subkey = hmac.new(master, label.encode(), hashlib.sha256).digest()
    return hmac.new(subkey, data, hashlib.sha256).hexdigest()
