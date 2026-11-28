# Decisions

Architecture decisions for this project: what was chosen, the alternatives considered, and why. Newest last.

## 1. Object storage is RustFS, not MinIO (2026-11-28, J001)

- **Decision:** the S3-compatible object store is RustFS, image `rustfs/rustfs:1.0.7`. Decided by the owner in session S-20261128-0146, replacing the MinIO named in the project directive.
- **Why:** the official MinIO images cannot be pulled any more (`minio/minio` on Docker Hub: repository does not exist; `quay.io/minio/minio`: 401 without login).
- **Alternatives:** Chainguard's MinIO build pinned by digest (works, but only its `latest` tag is free); another S3 server; an image supplied by the owner.
- **Checked:** RustFS 1.0.7 starts with a named volume on `/data`, answers `GET /health/ready` on port 9000 with 200, has `curl` in the image for a healthcheck, takes its root credentials from `RUSTFS_ACCESS_KEY` and `RUSTFS_SECRET_KEY`, and passed create bucket, head bucket, put and get with boto3 1.44.13 using path-style addressing. A missing bucket gives a 404 `ClientError`; wrong credentials give a 403 `ClientError`.
- **Consequence:** the app speaks only the S3 API, through one configurable endpoint, so the store can be swapped without code changes.

## 2. Stack and versions (2026-11-28, J001)

- **Decision:** the owner's preferred stack, unchanged.
  - Backend: Python 3.13 (`python:3.13-slim`), FastAPI, uvicorn, SQLAlchemy 2 with psycopg 3 (synchronous), Alembic, boto3, pydantic-settings. Tests: pytest, httpx2.
  - Frontend: React 19, TypeScript, Vite 8, Vitest 5 with Testing Library and jsdom, built on `node:24-slim`, served by `nginx:1.29-alpine`.
  - Database: `postgres:18`. Its data volume mounts at `/var/lib/postgresql` (the 18 image keeps data in `/var/lib/postgresql/18/docker`).
- **Why synchronous database access:** the heavy work is ffmpeg in worker processes, not request concurrency. Synchronous code is simpler to write, test and review.
- **Alternatives:** an async stack (asyncpg, aioboto3): more moving parts for no gain here. Django: brings an ORM, admin and auth this single-user app does not need.

## 3. Configuration (2026-11-28, J001)

- **Decision:** all configuration is environment variables. `.env.example` is committed with safe local defaults. Every Compose service loads `.env.example` first and then an optional, uncommitted `.env` that overrides it (`env_file` with `required: false`). `compose.yaml` uses no `${...}` interpolation.
- **Why:** `docker compose up -d --wait` must work from a clean clone, where no `.env` exists. Loading the example file as the base gives that without writing any default credential into `compose.yaml` or the code.
- **Consequence:** the backend reads the object store's credentials from the same variables the store itself uses, `RUSTFS_ACCESS_KEY` and `RUSTFS_SECRET_KEY`, so there is one copy of each value.
- **Alternatives:** `${VAR:-default}` in `compose.yaml` (duplicates every default); requiring a copy step before the first start (fails the clean-clone check).

## 4. Compose layout and ports (2026-11-28, J001)

- **Decision:** one `compose.yaml` at the repository root, project name `moments`, services `db`, `storage`, `backend`, `frontend`, plus `frontend-test` and lock-file helpers behind Compose profiles. Published ports bind to 127.0.0.1 only: the frontend on 8080 and the backend on 8000. The database and the object store are not published.
- **Why:** the app listens on localhost only (owner's decision). Nothing in job 1 needs the database or the store from the host.
- **The frontend container is nginx:** it serves the built files and proxies `/api/` to the backend, so the browser sees one origin and no CORS setup is needed.
- **Migrations run when the backend container starts** (`alembic upgrade head`, then uvicorn). A separate one-shot migration service was ruled out because a service that exits can make `docker compose up --wait` report failure.

## 5. Health API (2026-11-28, J001)

- **Decision:** `GET /api/health` returns

  ```json
  {"status": "ok", "checks": {"database": {"status": "ok"}, "storage": {"status": "ok"}}}
  ```

  with HTTP 200 when every check passes. When any check fails it returns HTTP 503 with `"status": "degraded"`, and the failing check is `{"status": "error", "detail": "<exception class name>"}`.
- **Why 503:** `docker compose up --wait` and any monitor can rely on the status code alone. The body has the same shape either way, so the status page reads it in both cases.
- **Why only the class name in `detail`:** exception messages can contain connection strings.
- **Checks:** database is `SELECT 1`; storage is a head request on the bucket. If the frontend cannot reach `/api/health` at all, the status page reports the backend as unreachable and the other two as unknown.

## 6. Object layout (2026-11-28, J001)

- **Decision:** one bucket, named by `S3_BUCKET` (default `moments`), created by the backend at startup if it does not exist. Later jobs separate kinds of object by key prefix (`originals/`, `previews/`, `thumbnails/`, `clips/`).
- **Alternatives:** one bucket per kind (more setup, no benefit for a single user); a one-shot bucket-creation container (see entry 4 on services that exit).

## 7. Job queue (2026-11-28, J001; first used in J002)

- **Decision:** background work is a `jobs` table in Postgres. Workers are the backend image started with a different command; each claims one row at a time with `SELECT ... FOR UPDATE SKIP LOCKED`. No message broker.
- **Why:** the directive fixes four parts (database, object storage, backend with workers, frontend). A Postgres queue adds none, survives restarts, and one failed job does not block the others.
- **Table `jobs`**, created by the first migration: `id` bigint identity primary key; `kind` text; `payload` jsonb default `{}`; `status` text default `queued`, one of `queued`, `running`, `succeeded`, `failed`; `attempts` integer default 0; `max_attempts` integer default 3; `run_after` timestamptz default now; `locked_at` timestamptz null; `locked_by` text null; `last_error` text null; `created_at` and `updated_at` timestamptz default now. Index on (`status`, `run_after`).
- **Not in job 1:** the worker service itself. Job 1 only creates the table, so that the database has a real first migration.
- **Alternatives:** Celery or RQ with Redis (a fifth service); in-process background tasks (lost on restart, compete with requests).

## 8. Tests and dependency locking (2026-11-28, J001)

- **Decision:** everything runs in containers; nothing is installed on the machine.
  - Backend tests: `docker compose run --rm backend pytest -q`. They run against the real Postgres and RustFS services from Compose, and apply the migrations themselves.
  - Frontend tests: `docker compose run --rm frontend-test`.
  - Python dependencies: direct dependencies in `backend/requirements.in`; the complete pinned set in `backend/requirements.txt`, generated by `docker compose run --rm backend-lock` (pip-tools in a container). One lock file serves both running and testing.
  - Frontend dependencies: exact versions in `frontend/package.json`, with `frontend/package-lock.json` generated by `docker compose run --rm frontend-lock`.
- **Why helper services for locking:** the commands contain no host paths or shell redirection, so they behave the same from PowerShell, cmd and bash.
- **Alternatives:** a separate test image (two images to keep in step); mocks instead of real services (would not prove the health checks).

## 9. Branches (2026-11-28, J001)

- **Decision:** the repository had no commits when work began. The job branch `job/J001-foundation` is therefore the first branch with history, and `main` is left without commits for the owner to create from it. Task branches `task/NNN-name` start from the job branch and are merged back into it with a fast-forward once accepted.
- **Why:** agents do not commit to the default branch (ground rule G6) and merging to `main` is not granted.

## 10. Dependencies added in J001 (2026-11-28)

Each is pinned through the lock file of its side (`backend/requirements.txt`, `frontend/package-lock.json`). One line per direct dependency; this list grows as tasks add them.

Backend:
- `fastapi` (task 002): the web framework for the API.
- `uvicorn` (task 002): the server that runs the FastAPI app.
- `pytest` (task 002): the test runner.
- `httpx2` (task 002): required by FastAPI's test client. Starlette 1.10 deprecates plain `httpx` for this and names `httpx2` as the replacement.
- `pip-tools` 7.7.0 (task 002): used only inside the `backend-lock` helper container to generate the lock file. Not installed in the backend image.
- `sqlalchemy` (task 003): database access and, later, the data model.
- `psycopg[binary]` (task 003): the Postgres driver (psycopg 3), with its prebuilt binary so no compiler is needed in the image.
- `alembic` (task 003, first used in task 004): database migrations.
- `pydantic-settings` (task 003): reads configuration from environment variables into typed settings.
- `boto3` (task 005): the S3 client for the object store. Chosen over the lighter `minio` client because later jobs need presigned multipart uploads, which boto3 supports directly.

## 11. The backend fails to start when the object store is unreachable (2026-11-28, J001)

- **Decision:** the bucket is created in the application's startup code. If the store cannot be reached then, the exception is not caught and the backend does not start. Once running, a store that goes away is reported by `GET /api/health` as a `storage` error with HTTP 503; the backend keeps running.
- **Why:** Compose starts the backend only after the store is healthy, so a failure at startup means something is really wrong, and a container that refuses to start is easier to notice than a backend that runs without its bucket.
- **Alternatives:** log and continue (leaves a backend that needs a manual restart to get its bucket); create the bucket from the health check (a GET request with a side effect).

Frontend (all task 006, exact versions in `frontend/package.json`):
- `react`, `react-dom`: the UI library the owner chose.
- `vite`, `@vitejs/plugin-react`: development server and production build.
- `typescript`, `@types/react`, `@types/react-dom`: the language the owner chose, and React's types.
- `vitest`, `jsdom`: the test runner and the browser-like environment it runs components in.
- `@testing-library/react`, `@testing-library/dom`: render components in tests and query them the way a person sees them.

## 12. The frontend is served by nginx (2026-11-28, J001)

- **Decision:** the `frontend` service is `nginx:1.29-alpine`. It serves the built files and proxies `/api/` to the backend. The owner granted pulling this image in session S-20261128-0146; the project directive's written grant (Postgres, MinIO, language runtimes) does not cover it.
- **Why:** later jobs upload files of several gigabytes and play video. nginx streams request bodies without buffering (`proxy_request_buffering off`, no body size limit) and handles range requests.
- **Alternatives offered to the owner:** serve the built files from the Node image with Vite's preview server (inside the written grant, not meant for production); let the backend serve them (no frontend container).
- **Details:** nginx resolves `backend` through Docker's DNS at request time (`resolver 127.0.0.11` and a variable in `proxy_pass`), so the page is served while the backend is down and the proxy recovers after a backend restart. Checked in scratch: with the backend stopped the page returns 200 and `/api/health` returns 502; after the backend starts again `/api/health` returns 200 without restarting nginx. The frontend container receives no environment file, so it never holds the database or storage credentials.

## 13. Uploads go through the backend in fixed-size parts (2026-11-28, J002)

- **Decision:** the browser cuts the file into parts of a size the server names (default 16 MiB) and sends each part in its own request. The backend passes each part on to the object store as one part of an S3 multipart upload, and completes the multipart upload at the end. The backend never holds more than one part in memory, whatever the file size.
- **API:**
  - `POST /api/videos` with `{"filename", "size_bytes", "content_type"}` returns 201 with `{"video": <video>, "part_size": <bytes>, "part_count": <n>}`.
  - `PUT /api/videos/{id}/parts/{n}` with the raw bytes of part `n` (1-based) returns 204. The body length must be exactly the expected length of that part. A part may be sent again.
  - `POST /api/videos/{id}/complete` checks that the store holds every part at its expected size, completes the upload, sets the video to `processing`, queues its processing job and returns the video.
  - `DELETE /api/videos/{id}` cancels an upload that is still `uploading`. A completed original is never deleted (project constraint), so any other status answers 409.
- **Why:** bounded memory by construction; a failed part is retried alone; progress is simple to show; every handler can be tested with small requests. Nothing but the backend needs to reach the object store, so the store stays unpublished and needs no CORS setup.
- **Alternatives:** one streaming request per file (no retry or resume, and request-body streaming in the web framework); presigned multipart URLs straight to the store (the store must be published to the browser, signed for a second host name, and configured for CORS).
- **Checked against RustFS 1.0.7:** create, upload part, repeat a part, list parts (sizes and ETags), complete, abort; a non-last part under 5 MiB is refused with `EntityTooSmall` at completion; ranged GET returns 206 with `Content-Range`, a range past the end gives `InvalidRange` (416).
- **The part upload handler is the one `async def` handler** (it must read the raw body); it calls the store in a worker thread. Everything else stays synchronous (decision 2).

## 14. Data model for videos (2026-11-28, J002)

- **Table `videos`:** `id` uuid primary key (made by the app, also used in object keys); `filename` text (as given by the browser, for display only); `content_type` text null; `size_bytes` bigint; `status` text, one of `uploading`, `processing`, `ready`, `failed`; `original_key` text; `upload_id` text null (the store's multipart upload id while uploading); `part_size` bigint; `duration_seconds` double null; `width` and `height` integer null (as displayed, after rotation); `rotation` integer null; `video_codec` text null; `has_audio` boolean null; `is_hdr` boolean null; `recorded_at` timestamptz null; `thumbnail_key` and `preview_key` text null; `error` text null; `created_at` and `updated_at` timestamptz default now. Index on `created_at`.
- **Object keys:** `originals/{id}/original.{ext}` (the extension only if it is 1 to 8 letters or digits, lower-cased; otherwise no extension), `thumbnails/{id}.jpg`, `previews/{id}.mp4`. The file name a person gave never appears in a key.
- **ORM:** SQLAlchemy declarative models in `backend/app/models.py` for `videos` and `jobs`. Migrations stay hand-written; a test compares the models with the migrated database so they cannot drift apart.
- **A video as the API returns it:** `id`, `filename`, `status`, `size_bytes`, `duration_seconds`, `width`, `height`, `recorded_at`, `created_at`, `error`, `thumbnail_url`, `preview_url`. The two URLs are null until the video is `ready`.

## 15. Processing a video (2026-11-28, J002)

- **Decision:** after an upload completes, one job of kind `process_video` probes the original, makes the thumbnail and the preview, and stores the results. ffmpeg and ffprobe read the original straight from the object store through a presigned URL on the internal endpoint, with range requests, so a multi-gigabyte original is never copied to local disk or held in memory. Only the thumbnail and the preview are written to a temporary folder before being uploaded.
- **ffmpeg comes from Debian** (`apt-get install ffmpeg` in the backend image, version 7.1.5 on 2026-11-28, with libx264, libx265, zscale and tonemap). The backend image grows from about 340 MB to about 970 MB. A static build from a third party was ruled out: it would add a download from a source nobody here vouches for.
- **Probe:** duration from the container; width and height swapped when the display matrix says 90 or 270 degrees; recording time from the `creation_time` tag, then `com.apple.quicktime.creationdate`; HDR when the transfer characteristic is `smpte2084` or `arib-std-b67`.
- **Preview:** H.264 high profile, `yuv420p`, AAC stereo at 128k when the source has audio, MP4 with the index at the front (`+faststart`). Long side at most 1280, never upscaled. Constant frame rate at the source's average rate, capped at 30. HDR sources are tone-mapped to SDR (zscale and tonemap, hable). Source metadata is not copied into the preview (it can hold a location).
- **Thumbnail:** one JPEG frame from second 1 (or the middle of a shorter clip), long side at most 640, tone-mapped when HDR.
- **Failure:** a file ffprobe cannot read, or one without a video stream, fails the video at once with a plain reason. Any other error is retried (decision 16).
- **Checked in scratch:** generated plain (H.264), phone-style (HEVC, rotation 90, variable frame rate, MOV, creation time) and HDR (HEVC 10-bit HLG) clips; the commands above produce the expected previews and thumbnails; ffprobe and ffmpeg read from a presigned URL when the index is at the end of the file.

## 16. Queue mechanics (2026-11-28, J002; extends decision 7)

- **Decision:** `backend/app/jobqueue.py` holds the only code that touches `jobs` rows: `enqueue`, `claim` (one row, `FOR UPDATE SKIP LOCKED`, sets `running`, adds one to `attempts`), `succeed`, and `fail` (back to `queued` with `run_after` 30 seconds times the attempt number later while attempts remain, otherwise `failed`).
- **Worker:** one process, `python -m app.worker`, the backend image with another command, as the Compose service `worker`. It polls once a second. When it starts it puts jobs left in `running` back to `queued`: with one worker, a running job at start-up can only be a leftover from a crash.
- **Consequence:** running more than one worker needs a lock timeout or a heartbeat first. Not needed for a single user.

## 17. Media delivery (2026-11-28, J002)

- **Decision:** `GET /api/videos/{id}/thumbnail` and `GET /api/videos/{id}/preview` are streamed from the object store by the backend in chunks, with support for one byte range per request (206, `Content-Range`, `Accept-Ranges: bytes`; 416 when the range cannot be served). 404 until the video is `ready`.
- **Why:** browsers need range requests to seek in a video. Serving through the backend keeps one origin and keeps the store unpublished.
- **Alternatives:** redirect to a presigned URL on the store (publishes the store and needs a second host name for signing).

## 18. Frontend structure for the library (2026-11-28, J002)

- **Decision:** no router and no new dependency. The app has two views, "Library" and "System status", switched by buttons at the top; the library is the first view. The library asks for the list again every 3 seconds while any video is `uploading` or `processing`.
- **Upload in the browser:** parts are cut with `File.slice` and sent one after the other with `fetch`; each part is tried up to 3 times. Progress is the share of parts sent.

## 19. Tests have their own database and bucket (2026-11-28, J002)

- **Decision:** the backend tests run in the database `moments_test` and the bucket `moments-test`. `backend/tests/conftest.py` sets `POSTGRES_DB` and `S3_BUCKET` before anything reads the settings, creates the database when it is missing, and its cleanup raises an error if it is ever pointed at another database or bucket.
- **Why:** tests that write videos clean up by deleting all videos, all jobs and every object in the bucket. Against the application's own data that would delete a person's library, originals included, and a running worker would take jobs the tests had queued. Up to task 018 the tests did run against the application's database and bucket; the library was empty, so nothing was lost.
- **Checked:** a marker row and a marker object placed in the application's database and bucket are still there after a full test run.
- **Alternatives:** a second Postgres and a second object store only for tests (two more containers); mocks instead of real services (decision 8 rules that out).

## 20. Frontend client for the videos API (2026-11-28, J002; extends decision 18)

- **Decision:** one module, `frontend/src/videos.ts`, holds the video type and every call to the videos API; each function takes the fetch function as a parameter, as `health.ts` does. The library asks for the newest 200 videos (the API's largest page) and shows the total; paging through more is left for later.
- **Upload rules:** an empty file is refused in the browser. A part is tried up to 3 times; a network failure or a 5xx answer is tried again, a 4xx answer is not, because the request itself is wrong. When a part or the final step fails for good, the browser cancels the unfinished upload on the server and reports the original error.
- **Why cancel:** an abandoned upload would leave stored parts that nothing ever removes and a row in the library that says `uploading` for ever. If the server cannot be reached at all, the cancel request fails too and that row stays; cleaning up stale uploads on the server is not part of this job.
- **Alternatives:** resuming an interrupted upload (the API could support it: it knows which parts it has; more state in the browser than this job needs); sending parts in parallel (faster on a network, no gain on localhost, and it holds several parts in memory).

## 21. The library view (2026-11-28, J002; refines decision 18)

- **Decision:** the library is one component, `Library`, that gets its two API functions as props. It asks for the list again every 3 seconds only while a video is `processing`, not while one is `uploading`: an upload done by this page ends with a new list anyway, and an abandoned upload never changes, so polling for it would never stop. Decision 18 said "uploading or processing".
- **Several files:** uploaded one after the other, each with its own progress line. A failed upload stays on the page with its reason and the next file goes ahead.
- **What a row shows:** thumbnail, file name, a line of facts (length, picture size, file size, recording date as far as known) and, unless the video is ready, its state or the reason it failed. Only a ready video has a play button. The player is one `<video controls>` with the preview and the thumbnail as poster.
- **Left out on purpose:** removing an abandoned upload from the list, paging beyond the newest 200 videos, and deleting a video (originals are never deleted).

## 22. The page shell (2026-11-28, J002; refines decision 18)

- **Decision:** `App` is a shell with the product name, two buttons and both views. Both views stay mounted; the one not chosen is hidden with the `hidden` attribute. The views come in as props with the real components as defaults.
- **Why:** an upload of several gigabytes takes minutes. If the library were unmounted while a person looks at the status view, its progress lines would be gone and the list would not be loaded again when the upload ends. The status view keeps asking for the health check every 10 seconds while hidden, which costs nothing on localhost.
- **Alternatives:** unmounting the hidden view (loses upload state); moving upload state up into the shell (more code for the same effect); a router (a dependency for two views).

## 23. Clips: data model (2026-11-28, J003)

- **Decision:** a table `clips`, one row per clip a person asked for: `id` (uuid), `video_id` (the video it is cut from), `name`, `start_seconds`, `end_seconds`, `status` (`processing`, `ready`, `failed`), `export_key` (the object key of the exported file, `clips/{id}.mp4`), the facts read from the exported file (`duration_seconds`, `width`, `height`, `size_bytes`), `error`, `created_at`, `updated_at`. The database checks that the start is not negative and the end is after the start.
- **Why a table of its own:** a clip is a person's decision (where it starts and ends, what it is called) plus a new file. The original is only read. Job 6 will list clips across videos to build a reel.
- **Alternatives:** clips as a JSON list on the video row (no queries across videos); a separate table for exported files, so one clip could have several exports (not needed until job 6 asks for a second shape).

## 24. Clips API (2026-11-28, J003)

- **Decision:** `POST /api/clips` with `video_id`, `name`, `start_seconds`, `end_seconds` creates the clip with status `processing` and queues its export in the same transaction. `GET /api/clips` lists clips, newest first, as `{"items", "total"}`, with `limit`, `offset` and an optional `video_id`. `GET /api/clips/{id}` returns one. `GET /api/clips/{id}/file` streams the exported MP4 with byte ranges; with `download=true` it is sent as an attachment named after the clip.
- **Rules for a new clip:** the video must be `ready` (409 otherwise). The name is trimmed and must be 1 to 200 characters. The start must be inside the video. An end past the video's end is moved to the end, because a person marks positions on the preview, whose length can differ from the original's by a frame. The clip must then be at least half a second long. Violations answer 422 with a plain sentence.
- **Left out on purpose:** renaming, changing and deleting a clip. A wrong cut is replaced by making another one.

## 25. Exporting a clip (2026-11-28, J003)

- **Decision:** a job of the kind `export_clip` with the clip's id. The existing worker runs it. ffmpeg reads the original through a presigned URL, seeks to the start, and encodes the wanted length anew.
- **Why encode anew:** copying the streams can only cut at key frames, which in phone footage are seconds apart; the job asks for half a second. Encoding gives a cut on the exact frame.
- **The file:** MP4 with H.264 (high profile, 8-bit 4:2:0, CRF 20), at most 1920 pixels on the longer side and at most 60 frames per second at a constant rate, AAC stereo at 160 kbit/s when the original has sound, the index at the front (`faststart`). HDR is tone-mapped to standard colour and rotation is applied, as for previews. This is what phones and messaging apps play without converting.
- **Metadata is removed** from the exported file. A phone's original can carry the place it was recorded; a clip is made to be passed on.
- **After the export** the file is probed and its real length, picture size and size in bytes are stored with the clip. A file that cannot be cut marks the clip `failed` with the reason.
- **Alternatives:** cutting the preview instead of the original (faster, but a 1280 pixel preview at 30 frames is not what a person wants to share); stream copy (see above); keeping the original's codec (HEVC clips do not play everywhere).

## 26. Clips in the page (2026-11-28, J003)

- **Decision:** the player becomes a panel of its own (`VideoPanel`): the video, under it the clip editor, under that the clips of this video. In the editor "Set start" and "Set end" take the player's current position; two number fields allow correcting them by tenths of a second; a bar shows the marked part of the video's length; a name field and "Export clip" send it. The list shows each clip's name, range, state and, when ready, a download link; it asks again every 3 seconds while a clip is being exported.
- **Why buttons and a bar, not draggable handles:** the player's own controls already move through the video precisely, with the picture to judge by. Draggable handles would be a second, worse way to do the same thing, and much more code.
- **Checked in a real browser:** the directive now grants a headless browser image. A scripted check walks through upload, play and cut and saves screenshots (task 037).

## 27. The page check (2026-11-28, J003)

- **Decision:** a check in a real headless browser lives in `e2e/`: a script for Playwright 1.65.1 in Playwright's own image, started with `compose.e2e.yaml` on top of `compose.yaml` under the project name `moments-e2e`. It walks through upload, play, mark, export, download and the status view in Chromium (a plain video) and in WebKit (phone footage), and saves screenshots to `e2e/out`.
- **Why a copy of the app under its own project name:** the check uploads videos and the app cannot delete one. A project name of its own gives it its own database and object storage; the copy publishes no ports, so it runs next to the real app; `down -v` with that project name throws it away.
- **Why it is not part of the ordinary test commands:** the image is 3.7 GB and a run takes three minutes. The unit tests stay fast; the page check is run before a job is closed and whenever the page changes.
- **New dependencies** (granted by the directive on 2026-11-28): the image `mcr.microsoft.com/playwright:v1.65.1-noble` (a headless browser, used only against the local app) and the npm package `playwright` 1.65.1 in `e2e/package.json` (the library that drives the browser; its version must match the image's).
- **Seen by the supervisor before the spec was written:** the same walk in Chromium, WebKit and Firefox against a scratch copy, all three passing, and the screenshots read: the layout holds at desktop and at phone width, a sideways phone video plays upright.
- **Alternatives:** the supervisor's own browser tool (needs a person to choose a browser each time, and leaves nothing repeatable); a browser check inside the frontend's unit tests (no real backend, no real video).

## 28. What the analysis reads, and with what (2026-11-28, J004)

- **Decision:** the analysis reads the video's preview (`previews/{id}.mp4`), not the original, through a presigned URL. It has the same timeline as the original, is already upright and in standard colour, and is at most 1280 pixels and 30 frames per second, so decoding it is several times cheaper. Two passes of ffmpeg over the preview, one for the sound and one for the picture, feed three readers:
  - **Sound levels:** ffmpeg decodes the sound once to a temporary file of 16 kHz mono 16-bit samples (about 115 MB per hour of video), which both the level reader and the speech recogniser read; a file rather than a pipe, so the existing `run_ffmpeg` with its time limit is reused and the sound is decoded once. The level reader reads it half a second (8000 samples) at a time and keeps, per window, the level in dB below full scale (from the root mean square) and the spectral flatness (geometric over arithmetic mean of the power spectrum, Hann window). The sound is never held whole. A last window shorter than a quarter of a second is dropped.
  - **Scene changes:** ffmpeg's `scdet` filter on a copy scaled to 320 pixels wide, threshold 10, only changed frames passed on, their `lavfi.scd.time` and `lavfi.scd.score` printed to a temporary file.
  - **Speech:** faster-whisper 1.2.1 with the multilingual `base` model (Hugging Face `Systran/faster-whisper-base`, revision `ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66`), int8 on the CPU, voice activity filter on, language detected. The sound is passed as float32 arrays of at most ten minutes each, with times shifted by the chunk's start, so a long video is never held whole. PyAV 19 breaks faster-whisper's own file decoding (`open() got an unexpected keyword argument 'metadata_errors'`); passing arrays avoids that code, and `av` is pinned below 19 so it cannot be hit by accident.
- **Laughter and cheering have no model of their own.** A window counts as crowd-like when it is at least 6 dB above the video's median level and its spectral flatness is at least 0.05: crowds, applause and laughter are noise-like, speech, music and tones are not (measured on generated sound: pink noise 0.10 to 0.21, speech 0.001 to 0.008, a tone below 0.002). A first threshold of 0.1 was too close: one window of random pink noise measured 0.099, so the test fixture now uses a fixed seed and the threshold sits halfway in the gap on a log scale. The reason shown says "cheering, applause or laughter", not which.
- **The model is part of the image.** The model files (about 145 MB) are downloaded once, when the image is built, at the pinned revision, into `/opt/whisper/base`; the app runs with `HF_HUB_OFFLINE=1`. No sound, transcript or request leaves the machine. When the model folder is missing, the analysis goes on without speech.
- **Measured on this machine (8 CPUs, 4 threads for the model), 5 seconds of generated speech:** `tiny` 4 s, `base` 8 s, `small` 25 s. Whisper works in 30 second windows, so this is roughly 4 times faster than real time for `base` and 1 times for `small`. All three transcribed the sentence correctly; with the activity filter on, 20 seconds of tone and noise gave no text.
- **Alternatives:** the `small` model (better on noisy speech, but a five minute video would take five minutes); an audio event classifier such as YAMNet or PANNs for laughter and cheering (needs TensorFlow or PyTorch, one to two gigabytes more image and another model download); reading the original (slower, and needs rotation and tone mapping again).

## 29. From signals to ranked candidates (2026-11-28, J004)

- **Decision:** two pure functions in `backend/app/moments.py`. The first turns each signal into events (kind, start, end, strength from 0 to 1, a detail text); the second groups events into candidates, scores and ranks them, and writes the reason.
- **Events:**
  - `loud`: windows at least 10 dB above the video's median level and above -45 dB; runs of them joined across gaps of up to 1 second, kept when at least 1 second long. Strength is the run's loudest window above the median, divided by 20, at most 1.
  - `crowd`: windows that are crowd-like (decision 28) and above -45 dB, joined and kept the same way. Strength 0.8.
  - `speech`: transcript segments of at least three words, joined across gaps of up to 1.5 seconds. Strength 0.6 when the text has an exclamation mark, else 0.4.
  - `scene`: each scene change, from the change to 4 seconds later (not past the end). Strength 0.2.
  - The median makes the thresholds relative to the video itself: a windy beach and a quiet room both have their own normal. The -45 dB floor keeps a nearly silent video from producing loud moments out of nothing.
- **Candidates:** events sorted by start; an event joins the group before it when it starts no later than 1 second after the group's end. A group becomes a candidate from 1 second before its first start to 1 second after its last end, kept inside the video; shorter than 3 seconds it is widened on both sides to 3; longer than 30 seconds it is cut to 30 around the middle of its strongest event. Score: 1 minus the product, over the kinds present, of (1 minus the strongest event of that kind), so different signals together score higher than one alone. Reason: one sentence per kind, strongest first. At most 12 candidates per video, ranked by score, then by start.
- **Why rules and not a learned model:** they can be tested with exact numbers, explained in the reason, and run on any CPU in milliseconds. Job 5 adds a vision model on top.

## 30. Data model for moments and transcripts (2026-11-28, J004)

- **`videos` gains** `analysis_status` (null when never analysed, `queued`, `done` or `failed`), `analysis_error` and `transcript_language`. Videos uploaded before job 4 have null and can be analysed from the page.
- **Table `moments`:** `id` (uuid), `video_id`, `rank` (1 is best), `score`, `reason`, `signals` (JSON list of the events that made it: kind, start, end, strength, detail), `suggested_start_seconds` and `suggested_end_seconds` (as the analysis proposed them, never changed), `start_seconds` and `end_seconds` (as the person adjusted them; equal to the suggestion at first), `status` (`suggested`, `accepted`, `dismissed`), `clip_id` (the clip made when it was accepted), `created_at`, `updated_at`. The database checks the range as for clips.
- **Table `transcript_segments`:** `id` (bigint identity), `video_id`, `start_seconds`, `end_seconds`, `text`, and `search_vector`, a stored generated column `to_tsvector('simple', text)` with a GIN index. The `simple` configuration does no stemming and so works the same for every language a holiday video may be in.
- **Why the suggestion is kept beside the adjustment:** the person's decision is what is saved and shown, but job 5 and any later tuning need to know what the analysis proposed.
- **Alternatives:** candidates as JSON on the video row (no per-candidate decisions or updates); a separate search engine (a fifth service, against decision 7's reasoning).

## 31. The analysis job (2026-11-28, J004)

- **Decision:** a job of the kind `analyse_video` with the video's id. `process_video` queues it in the same transaction in which the video becomes ready, and sets `analysis_status` to `queued`. The handler reads the three signals (no sound readers when the video has no sound), builds the candidates, and in one transaction removes any `suggested` moments and all transcript segments the video already has, inserts the new ones, and sets `analysis_status` to `done`. Its failure handler sets `failed` and the reason; the video itself stays `ready`, and the next job in the queue runs as usual.
- **Starting it by hand:** `POST /api/videos/{id}/analysis` queues it for a ready video whose analysis is null or `failed` (409 otherwise). This is how the videos uploaded before job 4 get their moments, and how a failed analysis is tried again. Analysing a video a second time once it is `done` is not offered, so a person's decisions are never replaced.
- **One worker still runs every job** (decision 16). An analysis takes about a quarter of the video's length; exports queued meanwhile wait for it.

## 32. Moments and search API (2026-11-28, J004)

- **Videos:** a video as the API returns it gains `analysis_status` and `analysis_error`.
- `GET /api/videos/{id}/moments` returns `{"analysis_status", "analysis_error", "items"}`, the items ordered by rank, dismissed ones included. One request gives the page everything it needs to show and to know whether to ask again.
- `PATCH /api/moments/{id}` with any of `start_seconds`, `end_seconds` and `status` (`suggested` or `dismissed`) saves an adjustment, a dismissal or an undo. The range rules are those of a new clip (decision 24). An accepted moment answers 409: its clip exists.
- `POST /api/moments/{id}/accept` with `name` and optionally `start_seconds` and `end_seconds` creates the clip and queues its export exactly as `POST /api/clips` does, marks the moment `accepted` with the clip's id, and returns `{"moment", "clip"}` with 201. Nothing is exported before this (owner's decision: the app suggests, a person decides).
- `GET /api/search?q=...` searches the transcripts with `websearch_to_tsquery('simple', q)` and returns `{"items", "total"}`, each item the video's id and file name, the segment's start and end and its text, best match first, at most `limit` (default 20, at most 100).
- **Alternatives:** moments under `/api/clips` (a moment is not a clip until accepted); a list endpoint across all videos (nothing needs it before job 6, which lists clips).

## 33. Moments in the page (2026-11-28, J004)

- **Decision:** the video panel shows, under the player, a bar with each candidate that is not dismissed as a block over the video's length; a click on a block moves the player there. Under the editor, a list of the candidates by rank: time range, score out of 100, reason, and the buttons Play, Dismiss (or Restore), two number fields to adjust the start and end with Save, and a name field with Accept that exports the clip. While the analysis is queued the list says so and asks again every 3 seconds; a video never analysed, or whose analysis failed, has a "Find moments" button.
- **Search:** a search field above the library list. A result shows the file name, the time and the words; a click opens that video's panel with the player at that time.
- **Alternatives:** draggable handles on the bar (decision 26 gives the reason against them); a separate page for moments (the decision belongs next to the player).
