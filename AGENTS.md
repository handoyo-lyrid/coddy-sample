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
- Language and runtime versions: Python 3.13 (backend, `python:3.13-slim`), TypeScript with React 19 on Node 24 (frontend), Postgres 18, RustFS 1.0.7 (S3-compatible object storage). Everything runs in containers; nothing is installed on the machine.
- Install command: none. Images are built by Docker Compose.
- Build command: `docker compose build`
- Run command: `docker compose up -d --wait`, stop with `docker compose down`
- Test command: `docker compose run --rm backend pytest -q` and `docker compose run --rm frontend-test`
- Lint or format command: none yet
- Default branch: `main`. It has no commits until the owner creates it from the first job branch (`agent/DECISIONS.md` entry 9).
- Code layout and conventions worth knowing: `compose.yaml` and `.env.example` at the root; `backend/` (FastAPI app in `backend/app`, tests in `backend/tests`, Alembic migrations in `backend/migrations`); `frontend/` (Vite app in `frontend/src`). Configuration is environment variables only, loaded from `.env.example` and an optional `.env` (`agent/DECISIONS.md` entry 3). Design decisions are in `agent/DECISIONS.md`. Some of these paths appear only as job 1 progresses.
