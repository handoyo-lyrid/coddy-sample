# Agent instructions

This project is built on a Coddy machine under the Coding Agent Framework.

## Your role

Read `START.md` in the machine's framework folder first: `<CODDY_HOME>/coding-agent-framework/START.md`, where `CODDY_HOME` is an environment variable and the standard location is `C:/repo/coddy`. It tells you your role from your launch prompt and what to read next.

- **Coder:** you need only `CODER.md` from that folder and your task spec. Stop reading this file here.
- **Supervisor:** read on after the framework files.

## Where things are

- `.coddy-agent/DIRECTIVE.md`: the project directive. What to build, in what order, and the rules and grants for this project. Written by a human.
- `.coddy-agent/settings.json`: which model and effort this project and each job run at. Written by a human.
- `.coddy-agent/jobs/`, `.coddy-agent/tasks/`, `.coddy-agent/reports/`, `.coddy-agent/DECISIONS.md`: the supervisor's and coder's working records.

This file holds facts about the project, not orders. Orders are in the directive.

## Project facts

Fill these in, or let the supervisor fill them in as the project takes shape. The supervisor copies what a task needs into its spec; the coder does not read this section.

- What this project is: Moments, a self-hosted web app that takes raw holiday videos, suggests the moments worth sharing, and lets a person review, trim and export them as short clips. Single user, localhost only. After job 4: upload and library, manual clips (mark, name, export, download), suggested moments (analysis of sound, speech and scene changes after processing; accept, adjust, dismiss) and search over the transcripts. Job 5 adds ranking with a vision model.
- Language and runtime versions: Python 3.13 (backend and worker, `python:3.13-slim`, with ffmpeg 7.1 from Debian in the image, and faster-whisper 1.2.1 with the `base` speech model downloaded into the image at build time), TypeScript 7 with React 19 on Node 24 (frontend, served by `nginx:1.29-alpine`), Postgres 18, RustFS 1.0.7 (S3-compatible object storage). Everything runs in containers; nothing is installed on the machine.
- Install command: none. Images are built by Docker Compose.
- Build command: `docker compose build backend worker frontend frontend-test`. Tests run from the built images, so rebuild after every code change. `backend` and `worker` are two image names built from the same folder.
- Run command: `docker compose up -d --wait` (five services: db, storage, backend, worker, frontend); after a code change `docker compose up -d --build --wait`; stop with `docker compose down`. The page is on `http://127.0.0.1:8080/`, the API on `http://127.0.0.1:8000/`. The worker's log: `docker compose logs worker`.
- Test command: `docker compose run --rm backend pytest -q` (332 tests after job 4; about five to seven minutes, the speech tests load the model; against the real database and object store but in their own database `moments_test` and bucket `moments-test`, so they never touch the app's data) and `docker compose run --rm frontend-test` (139 tests after job 4). Type check: `docker compose run --rm frontend-test npm run typecheck`. One backend test fails when a module, class or function has no docstring. Page check in a real headless browser, against a throwaway copy of the app: `docker compose -p moments-e2e -f compose.yaml -f compose.e2e.yaml run --build --rm page-check`, then the same with `down -v` in place of `run --build --rm page-check` (always with `-p moments-e2e`).
- Lock files: `docker compose run --rm backend-lock` regenerates `backend/requirements.txt` from `backend/requirements.in`; `docker compose run --rm frontend-lock` regenerates `frontend/package-lock.json`; `docker compose run --rm e2e-lock` regenerates `e2e/package-lock.json`. Never edit any of them by hand.
- Lint or format command: none yet
- Default branch: `main`, created by the owner's order from the job 1 branch. Each job is built on `job/JNNN-name` with one `task/NNN-name` branch per task, merged fast-forward into the job branch; the owner reviews and merges job branches.
- Code layout and conventions worth knowing: `compose.yaml` and `.env.example` at the root; `backend/` (FastAPI app and worker in `backend/app`, tests in `backend/tests`, Alembic migrations in `backend/migrations/versions`); `frontend/` (Vite app in `frontend/src`, `nginx.conf`); `e2e/` and `compose.e2e.yaml` (the page check). Backend modules: `videos.py` (upload and library routes), `clips.py` (clip routes and the file download), `delivery.py` (thumbnail and preview with byte ranges; `stream_object` is reused for clips), `media.py` (ffprobe and ffmpeg: `probe`, `make_thumbnail`, `make_preview`, `make_clip`), `signals.py` (sound levels and scene changes), `speech.py` (transcription), `moments.py` (pure functions: signals to events to ranked candidates), `moment_routes.py` (moments API), `search.py` (transcript search), `processing.py` (all job handlers: `process_video`, `analyse_video`, `export_clip` and their failure handlers, registered in `HANDLERS`), `jobqueue.py` and `worker.py` (the queue in the `jobs` table and the process that runs it, `python -m app.worker`), `models.py` (`Job`, `Video`, `Clip`, `Moment`, `TranscriptSegment`), `schemas.py`, `storage.py`, `db.py`, `config.py`, `health.py`. Frontend modules: `App.tsx` (shell with two views), `Library.tsx`, `VideoPanel.tsx` (player, moments, editor and clip list for one video), `MomentList.tsx`, `MomentRow.tsx`, `Search.tsx`, `ClipEditor.tsx`, `ClipList.tsx`, `StatusPage.tsx`, `videos.ts`, `clips.ts` and `moments.ts` (API clients), `health.ts`. Configuration is environment variables only, loaded from `.env.example` and an optional `.env` (`.coddy-agent/DECISIONS.md` entry 3). A video is never read into memory whole. Originals are never changed or deleted; a clip is a new object `clips/{id}.mp4`. Files use LF line endings, no byte-order mark and one final newline (`.gitattributes`). Design decisions are in `.coddy-agent/DECISIONS.md` (33 entries after job 4).
- Working with the coder on this machine: see `.coddy-agent/COACHING.md` (how to brief it, what went wrong and why) and `.coddy-agent/CODER-GUIDE.md` (its standing instructions, including how it writes files through the shell when its editing tool fails). Its shell is Windows PowerShell; acceptance commands must not depend on shell quoting, redirection or host paths.

## Compact Instructions

When this conversation is compacted or summarised, keep: the role, profile and effort from the launch prompt; the session ID; the project, job, task and attempt number in hand; the path of the job's `NEXT.md`; and this rule: after a compaction, reread `STATUS.md`, `NEXT.md` and `JOB.md` before doing anything else.
