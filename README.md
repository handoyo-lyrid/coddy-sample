# Moments

Moments is a self-hosted web app that takes raw holiday videos, suggests the moments worth sharing, and lets a person review, trim and export them as short clips.

It runs entirely on your own machine. It is for a single user, has no accounts, and listens on localhost only. Nothing is sent anywhere: there is no telemetry and no cloud service.

Current state: the library works. A person uploads videos from the browser, the app makes a thumbnail and a browser-playable preview for each one, and the library page lists the videos and plays them. Cutting clips and suggested moments come in later work.

## Requirements

- Docker with Docker Compose v2. Developed with Docker 29.9 and Compose 5.7.
- Nothing else needs to be installed. Python, Node, Postgres and the object store all run in containers.
- Ports 8000 and 8080 must be free on 127.0.0.1.
- The images need about 2.3 GB of disk space, and the image for the frontend tests another 0.5 GB. The backend image alone is about 1 GB, because it contains ffmpeg.

## Run it

Start everything:

```
docker compose up -d --wait
```

The first start builds the images and can take a few minutes. The command returns when all five services are up.

After changing code, or after fetching a newer version, rebuild and restart in one step:

```
docker compose up -d --build --wait
```

Open `http://127.0.0.1:8080/` in a browser. The page has two views, chosen with the buttons at the top: Library, which is shown first, and System status. The status view shows three rows, Backend, Database and Object storage, each marked OK, Error or Unknown, and refreshes every 10 seconds.

Stop everything:

```
docker compose down
```

Data is kept in two Docker volumes, `moments_db-data` and `moments_storage-data`, and survives `docker compose down`. The command `docker compose down -v` also deletes these volumes and with them all data.

## Using the library

1. Press "Add videos" and choose one or more video files. They are uploaded one after the other, and each shows its progress in percent.
2. A file is sent in parts of 16 MiB. Files of several gigabytes work, and neither the browser nor the backend ever holds a whole file in memory.
3. Keep the page open until an upload is finished. Closing or reloading the page stops it.
4. After the upload the video shows "Processing..." while the worker reads its length, picture size and recording time and makes a thumbnail and a preview. The list updates by itself.
5. A video that is ready has a Play button. The player shows the preview, not the original.

The preview is an MP4 with H.264 video and AAC stereo sound, at most 1280 pixels on its longer side and at most 30 frames per second. HDR video is converted to standard colours, and video that a phone recorded sideways is shown upright.

If a file is not a video, or cannot be read, its row shows "Failed:" and the reason.

The original file is stored unchanged. The app never modifies or deletes an original.

Known limits:

- The list shows the newest 200 videos.
- An upload that was interrupted leaves a row that says "Upload not finished", and there is no button to remove it yet.
- A video cannot be deleted yet.

## Services

| Service | Image | What it does |
|---|---|---|
| `db` | `postgres:18` | The database. Not reachable from outside Docker. |
| `storage` | `rustfs/rustfs:1.0.7` | S3-compatible object storage for video files. Not reachable from outside Docker. |
| `backend` | built from `backend/` (Python 3.13, FastAPI) | The API, on `http://127.0.0.1:8000`. Applies database migrations and creates its storage bucket when it starts. |
| `worker` | the same image as `backend` | Runs the background jobs: for each uploaded video it reads the facts about the file and makes the thumbnail and the preview with ffmpeg. Not reachable from outside Docker. |
| `frontend` | built from `frontend/` (React, served by nginx) | The web page, on `http://127.0.0.1:8080`. Passes requests under `/api/` on to the backend. |

To see what the worker is doing, read its log. It writes one line when a job starts and one when it finishes, with the outcome.

```
docker compose logs worker
```

## Health check

`GET /api/health` reports whether the backend can reach the database and the object storage. It is available at `http://127.0.0.1:8000/api/health` and, through the frontend, at `http://127.0.0.1:8080/api/health`.

When everything is reachable it answers with HTTP 200 and:

```json
{"status":"ok","checks":{"database":{"status":"ok"},"storage":{"status":"ok"}}}
```

When something is not reachable it answers with HTTP 503, `"status":"degraded"`, and the failing check carries an error name, for example:

```json
{"status":"degraded","checks":{"database":{"status":"ok"},"storage":{"status":"error","detail":"EndpointConnectionError"}}}
```

## API

The frontend uses these routes; they are also reachable directly on `http://127.0.0.1:8000`.

| Method and path | What it does |
|---|---|
| `GET /api/health` | The health check described above. |
| `POST /api/videos` | Starts an upload. The body is JSON with `filename`, `size_bytes` and `content_type`. Answers 201 with the new video, `part_size` and `part_count`. |
| `PUT /api/videos/{id}/parts/{n}` | Sends part `n` of the file as the request body. Parts are numbered from 1, and every part except the last is exactly `part_size` bytes long. Answers 204. |
| `POST /api/videos/{id}/complete` | Finishes the upload. The video's status becomes `processing`. Answers 409 with the numbers of the missing parts if any are missing. |
| `DELETE /api/videos/{id}` | Cancels an unfinished upload. A video whose upload is finished cannot be deleted. |
| `GET /api/videos` | The library, newest first, as `{"items": [...], "total": N}`. Query parameters: `limit` (1 to 200, default 50) and `offset`. |
| `GET /api/videos/{id}` | One video. |
| `GET /api/videos/{id}/thumbnail` | The JPEG thumbnail of a ready video. |
| `GET /api/videos/{id}/preview` | The MP4 preview of a ready video. It supports `Range` requests, so a browser can jump to any position. |

A video's `status` is `uploading`, `processing`, `ready` or `failed`. A failed video carries the reason in `error`.

## Configuration

All configuration is environment variables. Docker Compose loads `.env.example` first and then `.env` if it exists, so the app runs without any setup.

To change a value, copy `.env.example` to `.env` and edit the copy. `.env` is ignored by git; never commit it.

The values in `.env.example` are defaults for local use only.

| Variable | Default | Meaning |
|---|---|---|
| `POSTGRES_USER` | set in `.env.example` | Database user |
| `POSTGRES_PASSWORD` | set in `.env.example` | Database password |
| `POSTGRES_DB` | set in `.env.example` | Database name |
| `RUSTFS_ACCESS_KEY` | set in `.env.example` | Object storage access key |
| `RUSTFS_SECRET_KEY` | set in `.env.example` | Object storage secret key |
| `POSTGRES_HOST` | `db` | Database host as seen by the backend |
| `POSTGRES_PORT` | `5432` | Database port |
| `S3_ENDPOINT_URL` | `http://storage:9000` | Object storage endpoint as seen by the backend |
| `S3_BUCKET` | `moments` | Bucket the app stores its files in |
| `S3_REGION` | `us-east-1` | Region name sent to the object storage |
| `UPLOAD_PART_SIZE_BYTES` | `16777216` | Size of one part of an upload in bytes (16 MiB) |

Postgres reads its user, password and database name only when its volume is first created. Changing them later does not change an existing database.

## Tests

Backend tests (130 tests, about a minute and a half). They run against the real database and object storage, but in a database (`moments_test`) and a bucket (`moments-test`) of their own. They never touch the videos in the app, so it is safe to run them while the app is in use. They make their own small test videos with ffmpeg; the repository contains no media files.

```
docker compose run --rm backend pytest -q
```

Frontend tests (53 tests) and the type check:

```
docker compose run --rm frontend-test
docker compose run --rm frontend-test npm run typecheck
```

One of the backend tests fails when a module, class or function of the backend has no docstring.

The tests run from the built images, not from the folders on disk. After changing code, rebuild before testing:

```
docker compose build backend worker frontend frontend-test
```

## Dependencies

Backend: direct dependencies are listed in `backend/requirements.in`. The complete pinned set is `backend/requirements.txt`, which is generated, not edited by hand. After changing `requirements.in`:

```
docker compose run --rm backend-lock
```

Frontend: dependencies are listed with exact versions in `frontend/package.json`. After changing it, regenerate `frontend/package-lock.json`:

```
docker compose run --rm frontend-lock
```

Rebuild the images afterwards.

## Database migrations

Migrations are Alembic files in `backend/migrations/versions/`. The backend applies them every time it starts, and the tests apply them before they run.

To add one, create a new file in that folder that follows `0001_create_jobs.py`: give it a new `revision`, set `down_revision` to the previous revision, and write `upgrade()` and `downgrade()`. Then rebuild the backend image.

## Layout

```
compose.yaml          all services
.env.example          default configuration
backend/
  app/                the API and the worker (FastAPI, ffmpeg)
  migrations/         database migrations (Alembic)
  tests/              backend tests (pytest)
  requirements.in     direct dependencies
  requirements.txt    generated lock file
frontend/
  src/                the web page (React, TypeScript)
  nginx.conf          serves the page and proxies /api/
  package.json        dependencies
  package-lock.json   generated lock file
agent/                records of the agents that build this project
```
