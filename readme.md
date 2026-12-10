# Face Search App

Upload a photo of someone, get back every photo in your library that they appear in.

A face-recognition photo search built to explore the tradeoff between managed cloud vision APIs and open-source computer-vision models - combining both where each is the better tool.

> **Biometric system - read [GOVERNANCE.md](./GOVERNANCE.md) first.** Intended only for private, consented photo collections. Surveillance, identifying strangers, scraped images and high-impact decisions are prohibited. Every photo is approved by a human reviewer before it is searchable, and every match is verified by a human before it is shown.

## Governance

| | |
|---|---|
| Accountable owner | @laavanjan ([GOVERNANCE.md](./GOVERNANCE.md)) |
| Risk tier | High - [risk assessment](./docs/risk/risk-assessment.md), [risk register](./docs/risk/risk-register.md) |
| Human oversight | [docs/oversight/human-oversight.md](./docs/oversight/human-oversight.md) |
| Appeals & SLA | `/appeal` in the app - [docs/oversight/appeals-and-sla.md](./docs/oversight/appeals-and-sla.md) |
| Privacy & AI use | `/privacy` in the app - [docs/privacy/privacy-and-ai-use.md](./docs/privacy/privacy-and-ai-use.md) |
| Retention | [docs/privacy/data-retention-policy.md](./docs/privacy/data-retention-policy.md) |
| All artefacts | [docs/README.md](./docs/README.md) |

## How it works

The system splits detection and recognition into two separate concerns, each handled by the tool best suited to it:

**Indexing**

```mermaid
flowchart TD
    A[Upload photo] --> B[Detect faces - InsightFace + optional Rekognition]
    B --> C[Filter + score quality]
    C --> D[Generate embedding - ArcFace 512-d]
    D --> E[Store vector - Qdrant + payload]
```

Faces are stored as `pending` and only become searchable after a reviewer approves the photo.

**Search**

```mermaid
flowchart TD
    F[Reference photo + consent] --> G[Detect + embed largest face]
    G --> H[Cosine similarity over approved faces - Qdrant]
    H --> I[Review case - candidates hidden]
    I --> J[Reviewer approves / rejects / stops]
    J --> K[Approved matches released to requester]
```

Rekognition (when AWS is configured) contributes bounding-box quality scoring; identity matching is always done by ArcFace so we don't pay per-image for recognition. When AWS is blank, InsightFace handles both jobs - the app is fully usable locally with no cloud accounts.

## Tech stack

| Layer | Tool |
|---|---|
| Face detection + quality scoring | InsightFace (`buffalo_l`) - optional Amazon Rekognition |
| Face embedding | InsightFace / ArcFace (512-d) |
| Vector search | Qdrant (cloud, self-hosted, or in-memory) |
| Backend | FastAPI + Mangum (Lambda-ready) |
| Photo storage | Amazon S3 - local disk fallback |
| Frontend | Next.js 14 (App Router) + Tailwind |

## Repo layout

```
apps/backend/
  app/
    main.py              FastAPI app + Mangum handler
    config.py            pydantic-settings, feature toggles, governance settings
    security.py          API-key auth + role-based permissions
    logging_setup.py     log redaction of personal data
    routes/              upload - search - photos - gallery - review - appeals - admin
    services/
      face_engine.py     InsightFace loader + analyzer
      rekognition.py     Optional AWS quality scorer
      storage.py         S3 / local filesystem (private)
      vector_store.py    Qdrant client (cloud / memory)
      pipeline.py        sanitize -> detect -> embed -> upsert / search
      review.py          human approval gates (indexing + disclosure)
      controls.py        stop switch + config-change approval gate
      appeals.py         recourse
      retention.py       deletion + TTL sweep
      db.py, audit.py    governance store + audit log
    jobs/retention.py    one-shot retention sweep (cron / EventBridge)
  tests/                 pytest, synthetic data only, no model download
  Dockerfile
apps/frontend/
  app/                   /, /search, /gallery, /review, /admin, /appeal, /privacy, /signin
  components/            Dropzone, StatusBar, AuthImage, AppealForm, ConsentCheck, NavAuth
  lib/                   typed API client + session hook
docs/                    governance, risk, oversight, privacy, change records
scripts/                 governance document check
governance/                machine-readable governance records + evidence
infra/
  docker-compose.yml     local stack: backend + qdrant + frontend
  docker-compose.prod.yml  production stack (EC2, Caddy)
  deploy/                bootstrap + deploy scripts, Caddyfile, runbook
```

## Getting started

The app runs **with zero AWS credentials** - S3 falls back to local disk, Rekognition is skipped, and Qdrant runs in-memory. Set env vars later to graduate any of those to their cloud counterpart.

**Who can do what.** Visitors need no account: the home page lets anyone upload one photo of themselves and see which library photos they appear in (`PUBLIC_SEARCH_ENABLED=true`; rate limited, query photo not stored). The **admin** signs in at `/signin` with a username and password (`ADMIN_USERNAME`, `ADMIN_PASSWORD_HASH`) to add or delete photos. Make the hash with `python -m app.services.passwords` inside `apps/backend`. On the live server, `infra/deploy/set-admin-password.sh` does this for you.

For local scripts there is also a **single personal API key**: one key (`API_KEYS=me:owner:<token>` in `apps/backend/.env`) that can upload, search, review and administer, with no separate roles. Generate your own token (`python -c "import secrets; print(secrets.token_urlsafe(24))"`), put it in `.env`, and sign in at http://localhost:3000/signin with it. The example config also turns the human review steps off so photos are searchable right after upload; set `REQUIRE_INDEX_REVIEW` / `REQUIRE_SEARCH_REVIEW` to `true` for a shared deployment.

### Backend

```bash
cd apps/backend
python -m venv .venv
.venv\Scripts\activate           # Windows
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload
```

First request downloads the InsightFace `buffalo_l` model (~280 MB) into `~/.insightface`.

### Frontend

```bash
cd apps/frontend
npm install
npm run dev
```

Open http://localhost:3000. `/api/*` and `/photos/*` are proxied to the backend.

### Environment variables

AWS / Qdrant are optional - leave blank for local mode. See `apps/backend/.env.example` for the full list (access keys, review gates, legal basis, retention, timeouts).

```
API_KEYS=me:owner:token         # one personal account (legacy roles viewer/operator/reviewer/admin still exist for shared setups)
DATA_PROCESSING_LEGAL_BASIS=consent
PHOTO_RETENTION_DAYS=90
REQUIRE_INDEX_REVIEW=false
SEARCH_MIN_THRESHOLD=0.35
AWS_ACCESS_KEY_ID=
AWS_SECRET_ACCESS_KEY=
AWS_REGION=
S3_BUCKET_NAME=
QDRANT_URL=                # blank -> in-memory qdrant
QDRANT_API_KEY=
QDRANT_COLLECTION=faces
MIN_FACE_SIZE=40
MIN_DET_SCORE=0.5
LOCAL_PHOTO_DIR=./data/photos
ALLOWED_ORIGINS=http://localhost:3000
```

### Upload a whole folder (e.g. a Facebook album)

Download the album's photos to a folder, start the app, then:

```bash
python scripts/upload_folder.py "C:/Users/you/Downloads/album" --key <your token> --consent
```

It goes through subfolders, shows a result per photo, retries when the server is busy, and is resumable: run it again and finished photos are skipped (`--force` re-uploads, `--dry-run` only lists). `--consent` confirms everyone shown agreed to the processing. Then use the Search page with a photo of yourself. With the default in-memory Qdrant, uploaded photos are lost when the backend restarts - set `QDRANT_URL` or use the Docker setup below to keep them.

### One-command dev with Docker

```bash
docker compose -f infra/docker-compose.yml up --build
```

Spins up Qdrant, the FastAPI backend, and the Next.js frontend on `:3000`.

## API

Send `Authorization: Bearer <token>`. Permission in brackets.

| Method | Path | Body | Description |
|---|---|---|---|
| POST | `/upload` | multipart `file`, `consent` | [photos:write] Sanitize, detect, embed; faces stay `pending` until approved. |
| POST | `/search` | multipart `file`, `limit`, `threshold`, `consent` | [photos:search] Opens a review case; no matches returned yet. |
| GET | `/search/cases/{case_id}` | -- | Requester sees approved matches once the case is completed. |
| GET | `/photos/{photo_id}` | -- | [photos:read] Fetch stored photo. |
| DELETE | `/photos/{photo_id}?reason=` | -- | [photos:delete] Erase photo + all its vectors. |
| GET | `/gallery?limit=100` | -- | [photos:read] Indexed photos with review status and expiry. |
| GET/POST | `/review/photos`, `/review/photos/{id}` | `decision`, `reason` | [review:decide] Indexing approval queue. |
| GET/POST | `/review/cases/...` | see docs | [review:decide] Approve/reject candidates, manual match, complete/stop/escalate/reopen. |
| POST | `/appeals` | `category`, `reason`, refs, `contact` | Public. File an appeal; restricts the referenced photo. |
| GET | `/appeals/{id}` | -- | Public appeal status. |
| GET/POST | `/appeals`, `/appeals/{id}/resolve` | | [appeals:manage] Appeal queue. |
| GET/POST | `/admin/controls`, `/admin/config/approve`, `/admin/retention/run`, `/admin/audit` | | [system:control / audit:read] Stop switch, config approval, retention, audit log. |
| GET | `/policy` | -- | Public processing record (legal basis, retention, SLA). |
| GET | `/health` | -- | Status, pause state, config approval. |

Interactive docs live at `/docs`.

## Tests

```bash
cd apps/backend
pytest
```

Tests mock the InsightFace model and use only synthetic data ([docs/privacy/synthetic-data.md](./docs/privacy/synthetic-data.md)), so they run without downloading anything. They cover access control, the review gates, appeals, deletion, retention, metadata stripping and log redaction.

## Deploy notes

- `mangum` is wired up in `app/main.py`; ship the same container image to Lambda with an ARM64 image and set the handler to `app.main.handler`.
- Frontend deploys anywhere static (Vercel, Amplify, Firebase Hosting).
- Use Qdrant Cloud's 1 GB free cluster for production vector search; drop the URL and API key into the env vars.
- Enabling AWS or Qdrant Cloud is a data transfer: complete [docs/privacy/cross-border-transfer-assessment.md](./docs/privacy/cross-border-transfer-assessment.md) first. Changing these settings pauses indexing and search until an admin approves the change.
- On Lambda there is no long-lived process for the retention sweeper: schedule `python -m app.jobs.retention` hourly.
- `buffalo_l` weights are licensed for non-commercial research only - see [docs/privacy/training-data.md](./docs/privacy/training-data.md).

## Roadmap

See [TASKS.md](./TASKS.md). Phase 0-5 are wired up; deployment and portfolio polish are next.

## License

Code: MIT. The InsightFace `buffalo_l` model weights downloaded at runtime have their own non-commercial terms - see [docs/privacy/training-data.md](./docs/privacy/training-data.md).
