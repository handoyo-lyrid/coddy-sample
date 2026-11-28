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
