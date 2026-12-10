"""Password hashing for the admin account (stdlib scrypt, no extra packages).

Stored format (no "$" or "=", so it is safe in a .env / docker env_file):
    scrypt:<N>:<r>:<p>:<salt, base64url>:<hash, base64url>

Create one with:  python -m app.services.passwords   (prompts, prints the hash)
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os

N, R, P = 2**14, 8, 1


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.scrypt(password.encode(), salt=salt, n=N, r=R, p=P, dklen=32)
    return f"scrypt:{N}:{R}:{P}:{_b64(salt)}:{_b64(dk)}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt, digest = stored.split(":")
        if scheme != "scrypt":
            return False
        dk = hashlib.scrypt(password.encode(), salt=_unb64(salt), n=int(n), r=int(r), p=int(p), dklen=len(_unb64(digest)))
        return hmac.compare_digest(dk, _unb64(digest))
    except (ValueError, TypeError):
        return False


if __name__ == "__main__":  # pragma: no cover
    import getpass

    pw = getpass.getpass("New admin password: ")
    if len(pw) < 10 or pw != getpass.getpass("Repeat it: "):
        raise SystemExit("Passwords differ or are shorter than 10 characters.")
    print(hash_password(pw))
