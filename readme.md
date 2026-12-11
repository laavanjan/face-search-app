# Face Search App

Upload a photo of someone, get back every photo in your library that they appear in.

A face-recognition photo search built to explore the tradeoff between managed cloud vision APIs and open-source computer-vision models - combining both where each is the better tool. A personal project.

## What you can do

| Page | Who | What it is for |
|---|---|---|
| Find yourself (`/`) | anyone | Upload a face photo, or click a demo photo, and see the matching photos |
| About (`/about`) | anyone | What the project is, in plain English |
| Library (`/gallery`) | anyone | Look at all the photos (read-only) |
| Add photos (`/upload`) | admin | Add photos to the library |

The photo you search with is not saved. Matches can be wrong. Each visitor can search 8 times per 10 minutes and 40 times a day (`PUBLIC_SEARCH_PER_10MIN`, `PUBLIC_SEARCH_PER_DAY`).

### Demo photos

The home page offers the pictures in `apps/backend/app/demo_samples/` (`sample-1.jpg`, `sample-2.jpg`, ...) so visitors can try the search without their own photo. A demo search only finds something if the library has photos of the same person. Replace the files to change the demo, or delete them to hide it.

## How it works

**Indexing** (admin)

```mermaid
flowchart TD
    A[Upload photo] --> B[Detect faces - InsightFace + optional Rekognition]
    B --> C[Filter + score quality]
    C --> D[Generate embedding - ArcFace 512-d]
    D --> E[Store vector - Qdrant + payload]
```

**Search** (anyone)

```mermaid
flowchart TD
    F[Your photo, or a demo photo] --> G[Detect + embed largest face]
    G --> H[Cosine similarity - Qdrant]
    H --> I[Matching photos, as short-lived links]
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
    config.py            settings
    security.py          admin sign-in / API key
    routes/              upload - photos - public (search + demo) - auth
    services/            face_engine - rekognition - storage - vector_store - pipeline
    demo_samples/        photos offered on the home page (delete them to hide the demo)
  tests/                 pytest, synthetic data, no model download
apps/frontend/
  app/                   / (search), /about, /upload, /gallery, /signin
infra/                   docker compose (local + production) and AWS deploy scripts
scripts/upload_folder.py upload a whole folder
```

## Getting started

The app runs **with zero AWS credentials** - S3 falls back to local disk, Rekognition is skipped, and Qdrant runs in-memory. Set env vars later to graduate any of those to their cloud counterpart.

**Who can do what.** Anyone can search from the home page, no account. The **admin** signs in at `/signin` with a username and password (`ADMIN_USERNAME`, `ADMIN_PASSWORD_HASH`) to add or delete photos. Make the hash with `python -m app.services.passwords` inside `apps/backend`. On the live server, `infra/deploy/set-admin-password.sh` does this for you. Scripts can use an API key instead (`API_KEYS=me:owner:<token>`).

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

AWS / Qdrant are optional - leave blank for local mode. See `apps/backend/.env.example` for the full list.

### Upload a whole folder (e.g. a Facebook album)

Download the album's photos to a folder, start the app, then:

```bash
python scripts/upload_folder.py "C:/Users/you/Downloads/album" --site https://your-site --user admin
```

It goes through subfolders, shows a result per photo, retries when the server is busy, and is resumable: run it again and finished photos are skipped (`--force` re-uploads, `--dry-run` only lists). Then search from the home page. With the default in-memory Qdrant, uploaded photos are lost when the backend restarts - set `QDRANT_URL` or use the Docker setup below to keep them.

### One-command dev with Docker

```bash
docker compose -f infra/docker-compose.yml up --build
```

Spins up Qdrant, the FastAPI backend, and the Next.js frontend on `:3000`.

## API

Admin routes need `Authorization: Bearer <token>`.

| Method | Path | Who | Description |
|---|---|---|---|
| POST | `/public/search` | anyone | Multipart `file`; returns matching photos. Rate limited. |
| GET/POST | `/public/demo`, `/public/demo/{sample}`, `/public/demo/{sample}/search` | anyone | Demo photos. |
| POST | `/upload` | admin | Multipart `file`; searchable at once. |
| GET | `/public/library` | anyone | List every photo (read-only), with short-lived links. |
| GET | `/photos/{photo_id}` | admin | Fetch a photo. |
| DELETE | `/photos/{photo_id}` | admin | Remove a photo and its face data (admin can also do this from the Library page). |
| POST | `/auth/login`, `/auth/logout` | -- | Admin sign-in. |
| GET | `/health` | anyone | Status. |

Interactive docs live at `/docs`.

## Tests

```bash
cd apps/backend
pytest
```

## Deploy notes

- Pushing to `main` deploys to EC2: see [infra/deploy/README.md](./infra/deploy/README.md).
- `mangum` is wired up in `app/main.py` if you prefer Lambda.
- Photos stay until you delete them.

## License

Code: MIT. The InsightFace `buffalo_l` model weights downloaded at runtime are licensed for non-commercial research only.
