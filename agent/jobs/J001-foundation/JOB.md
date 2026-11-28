# J001: Foundation

Status: OPEN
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
Not closed yet.
