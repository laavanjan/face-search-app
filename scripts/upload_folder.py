"""Upload a whole folder of photos (e.g. a downloaded Facebook album) to Face Search.

    python scripts/upload_folder.py "C:/Users/me/Downloads/album" --consent

Uses only the Python standard library. The access key is read from --key or the
FACE_SEARCH_KEY environment variable (the token from API_KEYS in apps/backend/.env).

- Looks in subfolders too; takes .jpg .jpeg .png .webp.
- Resumable: finished photos are remembered in <folder>/.face-search-uploaded.json,
  so re-running skips them (use --force to upload everything again).
- Photos the server can't use (no detectable face, unsupported type) are reported and skipped.
- Waits and retries when the server asks you to slow down (HTTP 429/503).
- --dry-run lists what would be uploaded without sending anything.

By passing --consent you confirm everyone shown has agreed to their photos being
processed (see /privacy in the app). Use --minors-present together with
--guardian-consent if anyone under 18 is shown; those photos always get review.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

EXTS = {".jpg", ".jpeg", ".png", ".webp"}
STATE_NAME = ".face-search-uploaded.json"


def multipart(fields: dict[str, str], filename: str, data: bytes, ctype: str) -> tuple[bytes, str]:
    boundary = uuid.uuid4().hex
    parts: list[bytes] = []
    for k, v in fields.items():
        parts.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
        )
    parts.append(
        (
            f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\n'
            f"Content-Type: {ctype}\r\n\r\n"
        ).encode()
        + data
        + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def upload_one(api: str, key: str, path: Path, fields: dict[str, str], retries: int = 4) -> tuple[str, str]:
    """Returns (status, message): status is ok | skipped | error."""
    ctype = mimetypes.guess_type(path.name)[0] or "image/jpeg"
    body, content_type = multipart(fields, path.name, path.read_bytes(), ctype)
    for attempt in range(retries + 1):
        req = urllib.request.Request(
            f"{api}/upload",
            data=body,
            method="POST",
            headers={"Authorization": f"Bearer {key}", "Content-Type": content_type},
        )
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                out = json.load(r)
            return "ok", out.get("message", "uploaded")
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")
            try:
                detail = json.loads(detail).get("detail", detail)
            except ValueError:
                pass
            if e.code in (429, 503) and attempt < retries:
                wait = int(e.headers.get("Retry-After", "0") or 0) or 10 * (attempt + 1)
                print(f"    server busy ({e.code}); waiting {min(wait, 90)}s...", flush=True)
                time.sleep(min(wait, 90))
                continue
            if e.code in (400, 415, 422):  # this photo can't be used (no face, bad type, too big)
                return "skipped", f"{e.code}: {detail}"
            if e.code in (401, 403):
                sys.exit(f"Access key rejected ({e.code}). Check --key / FACE_SEARCH_KEY.")
            return "error", f"{e.code}: {detail}"
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if attempt < retries:
                time.sleep(5 * (attempt + 1))
                continue
            return "error", f"connection problem: {e}"
    return "error", "gave up"


def main() -> int:
    ap = argparse.ArgumentParser(description="Upload a folder of photos to Face Search.")
    ap.add_argument("folder", type=Path)
    ap.add_argument("--api", default=os.environ.get("FACE_SEARCH_API", "http://localhost:8000"), help="backend URL")
    ap.add_argument("--key", default=os.environ.get("FACE_SEARCH_KEY"), help="access key (or set FACE_SEARCH_KEY)")
    ap.add_argument("--consent", action="store_true", help="confirm everyone shown consents (required)")
    ap.add_argument("--minors-present", action="store_true", help="someone under 18 is shown")
    ap.add_argument("--guardian-consent", action="store_true", help="a parent/guardian consented (needed with --minors-present)")
    ap.add_argument("--force", action="store_true", help="re-upload photos already uploaded before")
    ap.add_argument("--dry-run", action="store_true", help="list files, send nothing")
    a = ap.parse_args()

    if not a.folder.is_dir():
        return print(f"Not a folder: {a.folder}") or 2
    files = sorted(p for p in a.folder.rglob("*") if p.is_file() and p.suffix.lower() in EXTS)
    if not files:
        return print("No .jpg/.jpeg/.png/.webp photos found.") or 1
    if a.dry_run:
        print(f"{len(files)} photo(s) would be uploaded from {a.folder}")
        for p in files[:20]:
            print("  ", p.relative_to(a.folder))
        if len(files) > 20:
            print(f"   ... and {len(files) - 20} more")
        return 0
    if not a.key:
        return print("Missing access key: pass --key or set FACE_SEARCH_KEY.") or 2
    if not a.consent:
        return print("Pass --consent to confirm everyone shown has agreed to the processing (see /privacy).") or 2
    if a.minors_present and not a.guardian_consent:
        return print("--minors-present needs --guardian-consent (parent/guardian consent).") or 2

    state_file = a.folder / STATE_NAME
    done: dict[str, str] = {}
    if state_file.exists() and not a.force:
        done = json.loads(state_file.read_text(encoding="utf-8"))

    fields = {
        "consent": "true",
        "minors_present": str(a.minors_present).lower(),
        "guardian_consent": str(a.guardian_consent).lower(),
    }
    api = a.api.rstrip("/")
    counts = {"ok": 0, "skipped": 0, "error": 0, "already": 0}
    problems: list[str] = []
    for i, p in enumerate(files, 1):
        rel = str(p.relative_to(a.folder))
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        if digest in done:
            counts["already"] += 1
            print(f"[{i}/{len(files)}] already uploaded: {rel}")
            continue
        status, msg = upload_one(api, a.key, p, fields)
        counts[status] += 1
        print(f"[{i}/{len(files)}] {status}: {rel} - {msg}", flush=True)
        if status == "ok":
            done[digest] = rel
            state_file.write_text(json.dumps(done, indent=0), encoding="utf-8")
        else:  # skipped / error photos are not remembered, so a later run tries them again
            problems.append(f"{rel}: {msg}")

    print(
        f"\nDone. uploaded {counts['ok']}, skipped {counts['skipped']} (no face / unsupported), "
        f"already done {counts['already']}, failed {counts['error']}."
    )
    for line in problems:
        print("  failed:", line)
    return 1 if counts["error"] else 0


if __name__ == "__main__":
    sys.exit(main())
