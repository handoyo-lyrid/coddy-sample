# J001: Foundation

Status: DONE
Opened: 2026-11-28 by S-20261128-0146
Source: project directive work queue item "Foundation"
Project directive updated: 2026-11-27
Main directive updated: 2026-11-28

## Settings
None set on the work queue item. Machine defaults apply: supervisor `supervisor-default` at effort `high`, coder `coder-default`, no escalation profiles.

## Goal
A running skeleton. Docker Compose starts Postgres, object storage, the backend and the frontend. The database has migrations. The frontend shows a status page reporting whether the backend, database and object storage are reachable. A README explains how to run and test.

## Done when
- `docker compose up -d --wait` exits 0.
- `GET /api/health` returns 200 and reports the database and storage as ok.
- The backend and frontend test commands both pass from a clean clone:
  - `docker compose run --rm backend pytest -q`
  - `docker compose run --rm frontend-test`

## Approach
Build from the bottom up, one service per task, so every task ends with something that can be started and checked: infrastructure, then the backend and its two dependency checks, then the frontend, then the README. The supervisor verifies the "Done when" list from a fresh clone of the job branch before closing the job.

Decisions: `agent/DECISIONS.md` entries 1 to 9.

## Tasks

| ID | Title | Status |
|---|---|---|
| 001 | compose-infra: Postgres and RustFS in Docker Compose | accepted |
| 002 | backend-skeleton: FastAPI app, image, lock file, `/api/health` | accepted |
| 003 | database-access: settings, engine, database health check | accepted |
| 004 | migrations: Alembic, first migration (`jobs` table), run at container start | accepted |
| 005 | storage: S3 client, bucket at startup, storage check | accepted |
| 006 | frontend-toolchain: Vite, React, TypeScript, Vitest, lock file, test container | accepted |
| 007 | status-page: fetch `/api/health`, show backend, database and storage | accepted |
| 008 | frontend-image: nginx runtime, `/api` proxy, `frontend` service | accepted |
| 009 | readme: how to run and test | accepted |

## Outcome
Closed 2026-11-28T03:19Z by S-20261128-0146. Nine tasks, each accepted on the first attempt with the default coder profile. Job branch: `job/J001-foundation`.

Delivered:
- `docker compose up -d --wait` starts four services, all with healthchecks: Postgres 18, RustFS 1.0.7 (S3-compatible object storage), the backend (Python 3.13, FastAPI) and the frontend (React 19 and TypeScript, served by nginx). Only the backend (8000) and the frontend (8080) are published, both on 127.0.0.1.
- `GET /api/health` returns 200 and reports the database and the storage as ok; it returns 503 with the failing check named when either is unreachable.
- The database has Alembic migrations, applied when the backend starts. The first one creates the `jobs` table for the background queue of decision 7.
- The backend creates its storage bucket at startup.
- The frontend shows a status page for backend, database and object storage, refreshed every 10 seconds.
- A README explains how to run, check, configure and test.
- 18 backend tests against the real database and object store, 12 frontend tests, pinned lock files on both sides.

Verified by the supervisor from a fresh clone of the job branch at commit d218443, with images built without cache, under a separate Compose project name with fresh volumes:
- `docker compose up -d --wait`: exit 0, four services healthy.
- `GET /api/health` on port 8000 and through the frontend on port 8080: 200, `{"status":"ok","checks":{"database":{"status":"ok"},"storage":{"status":"ok"}}}`.
- `docker compose run --rm backend pytest -q`: 18 passed.
- `docker compose run --rm frontend-test`: 12 passed.

Changed from the directive, by the owner's decision in this session:
- RustFS in place of MinIO, because the official MinIO images can no longer be pulled (decision 1).
- nginx is pulled to serve the frontend, which the written grant did not cover (decision 12).

Left out, and why:
- The background worker service. Job 1 only creates its table; the worker arrives with the first work for it, in job 2 (decision 7).
- A look at the status page in a real browser. The page's behaviour is covered by component tests, and the served page, stylesheet and API proxy were checked over HTTP, but nobody has looked at it (journal, task 008).
- `main` still has no commits. The owner creates it from this branch (decision 9).
