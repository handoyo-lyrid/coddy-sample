# J002: Library: upload and browse

Status: OPEN
Opened: 2026-11-28 by S-20261128-0323
Source: project directive work queue item "Library: upload and browse"
Project directive updated: 2026-11-27
Main directive updated: 2026-11-28

## Settings
None set on the work queue item. Machine defaults apply: supervisor `supervisor-default` at effort `high`, coder `coder-default`, no escalation profiles.

## Goal
A person can upload videos of several gigabytes from the browser without the backend holding the file in memory. Originals go to object storage. For each video the app records duration, resolution and recording time, makes a poster thumbnail, and makes a browser-playable preview. The library page lists videos and plays them.

## Done when
- An automated test uploads a generated sample clip, then finds it in the library API with correct duration, a thumbnail and a playable preview.
- Phone-style input (HEVC, rotated, variable frame rate) is covered by at least one test.
- Project constraint for every job: the README is current and all tests pass from a clean clone (`docker compose run --rm backend pytest -q`, `docker compose run --rm frontend-test`).

## Approach
Backend first, bottom up, each task testable on its own: media probing with ffmpeg, the data model, the job queue, the upload API, the library API, thumbnail and preview generation, the worker that ties them together, media delivery with range requests, the worker service. Then the frontend: API client and upload logic, then the library page. The supervisor verifies the "Done when" list from a fresh clone before closing the job, and uploads a clip through the running system once.

Added on 2026-11-28 by S-20261128-0447: the framework moved to version 0.4 while this job was open. Its new ground rule G19 says undocumented code is not finished, and most backend modules written before it have no doc comments. Tasks 024 to 026 add them, without changing behaviour, and a test keeps every backend module documented from then on. The frontend files written in job 1 get their comments in the frontend tasks. The README task (023) runs last, so it describes the finished job. The job now has 19 tasks (the last documentation task was split in two, 026 and 028, because 31 docstrings are too many for one coder run of nine minutes): the library page was split into the view itself (022) and the page shell that shows it (027), because together they touch seven files.

Decisions: `agent/DECISIONS.md` entries 13 to 19 (and 7 for the queue table).

## Tasks

| ID | Title | Status |
|---|---|---|
| 010 | media-probe: ffmpeg in the backend image, `probe()`, generated test clips | accepted |
| 011 | video-model: ORM models, `videos` table migration, sessions | accepted |
| 012 | job-queue: enqueue, claim, succeed, fail and retry | accepted |
| 013 | upload-start: `POST /api/videos`, video JSON shape | accepted |
| 014 | upload-parts: send parts, complete, cancel | accepted |
| 015 | library-api: list and get videos | accepted |
| 016 | media-transform: thumbnail and preview generation | accepted |
| 017 | process-video: the processing job and the worker loop | accepted |
| 018 | media-delivery: thumbnail and preview endpoints with range requests | accepted |
| 019 | test-isolation: tests use their own database and bucket | accepted |
| 020 | worker-service: `worker` in Compose | accepted |
| 021 | frontend-api: video client and chunked upload | accepted |
| 022 | frontend-library: the library view as a component (upload, list, player) | accepted |
| 027 | frontend-shell: two views switched by buttons, status page in its own file, comments in the job 1 frontend files | accepted |
| 024 | docs-core: document config, db, storage, health and main; a test that every backend module is documented | accepted |
| 025 | docs-data: document models, schemas and the job queue; comments in the job 1 frontend files | accepted |
| 026 | docs-api: document the upload and library routes and the clip helpers | accepted |
| 028 | docs-media: document the media functions and the test setup; the documentation test covers everything | accepted |
| 023 | readme: bring the README up to date (runs last) | accepted |

## Outcome
Not closed yet.
