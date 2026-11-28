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
| 002 | backend-skeleton: FastAPI app, image, lock file, `/api/health` | planned |
| 003 | database: settings, engine, Alembic, first migration, database check | planned |
| 004 | storage: S3 client, bucket at startup, storage check | planned |
| 005 | frontend-app: Vite, React and TypeScript status page with tests | planned |
| 006 | frontend-image: nginx image, `/api` proxy, compose services | planned |
| 007 | readme: how to run and test | planned |

## Outcome
Not closed yet.
