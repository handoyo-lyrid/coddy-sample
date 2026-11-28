# Agent instructions

This project is built on a Coddy machine under the Coding Agent Framework.

## Your role

Read `START.md` in the machine's framework folder first: `<CODDY_HOME>/coding-agent-framework/START.md`, where `CODDY_HOME` is an environment variable and the standard location is `C:/repo/coddy`. It tells you your role from your launch prompt and what to read next.

- **Coder:** you need only `CODER.md` from that folder and your task spec. Stop reading this file here.
- **Supervisor:** read on after the framework files.

## Where things are

- `agent/DIRECTIVE.md`: the project directive. What to build, in what order, and the rules, settings and grants for this project. Written by a human.
- `agent/jobs/`, `agent/tasks/`, `agent/reports/`, `agent/DECISIONS.md`: the supervisor's and coder's working records.

This file holds facts about the project, not orders. Orders are in the directive.

## Project facts

Fill these in, or let the supervisor fill them in as the project takes shape. The supervisor copies what a task needs into its spec; the coder does not read this section.

- What this project is: Moments, a self-hosted web app that takes raw holiday videos, suggests the moments worth sharing, and lets a person review, trim and export them as short clips. Single user, localhost only.
- Language and runtime versions: Python 3.13 (backend, `python:3.13-slim`), TypeScript 7 with React 19 on Node 24 (frontend, served by `nginx:1.29-alpine`), Postgres 18, RustFS 1.0.7 (S3-compatible object storage). Everything runs in containers; nothing is installed on the machine.
- Install command: none. Images are built by Docker Compose.
- Build command: `docker compose build backend frontend frontend-test`. Tests run from the built images, so rebuild after every code change.
- Run command: `docker compose up -d --wait`, stop with `docker compose down`. The page is on `http://127.0.0.1:8080/`, the API on `http://127.0.0.1:8000/`.
- Test command: `docker compose run --rm backend pytest -q` (18 tests after job 1, against the real database and object store) and `docker compose run --rm frontend-test` (12 tests after job 1). Type check: `docker compose run --rm frontend-test npm run typecheck`.
- Lock files: `docker compose run --rm backend-lock` regenerates `backend/requirements.txt` from `backend/requirements.in`; `docker compose run --rm frontend-lock` regenerates `frontend/package-lock.json`. Never edit either by hand.
- Lint or format command: none yet
- Default branch: `main`. It has no commits until the owner creates it from the first job branch (`agent/DECISIONS.md` entry 9).
- Code layout and conventions worth knowing: `compose.yaml` and `.env.example` at the root; `backend/` (FastAPI app in `backend/app`, tests in `backend/tests`, Alembic migrations in `backend/migrations/versions`); `frontend/` (Vite app in `frontend/src`, `nginx.conf`). Configuration is environment variables only, loaded from `.env.example` and an optional `.env` (`agent/DECISIONS.md` entry 3). A dependency check for `GET /api/health` is a function registered in `CHECKS` in `backend/app/health.py`. Files use LF line endings and no byte-order mark (`.gitattributes`). Design decisions are in `agent/DECISIONS.md`.
- Working with the coder on this machine: its shell is PowerShell. Acceptance commands must not depend on shell quoting, redirection or host paths; tell it to create files with its file tool and to write no byte-order mark.
