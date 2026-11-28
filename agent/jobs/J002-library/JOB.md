# J002: Library: upload and browse

Status: DONE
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

## Proposed changes to the directive
For the owner. The supervisor has not edited the directive.

1. "What the owner has decided", the line on the four parts: it names MinIO. The official MinIO images can no longer be pulled, and on 2026-11-28 the owner chose RustFS (decision 1). Suggested wording: "S3-compatible object storage (RustFS)". There are also five services now, with the worker.
2. "Granted", the line on container images: it lists Postgres, MinIO and language runtimes. The frontend is served by `nginx:1.29-alpine`, which the owner allowed in conversation (decision 12). Suggested wording: "Pull public container images for Postgres, RustFS, nginx and language runtimes."
3. A possible new grant: a headless browser image for scripted page checks (for example Playwright's). The page has not been seen in a real browser by an agent: the framework's skill puts a scripted browser in the project's containers first, and no grant covers such an image.

## Outcome
Closed on 2026-11-28 by S-20261128-0447. Delivered on branch `job/J002-library`, 19 tasks (010 to 028).

- **Upload:** the browser cuts a file into parts of 16 MiB and sends them one after the other through the backend into a multipart upload of the object storage. Neither side holds more than one part in memory. A failed part is tried three times; an upload that fails for good is cancelled on the server. Originals are stored unchanged and no route modifies or deletes one.
- **Processing:** a worker service takes a job from the queue in the database, reads duration, picture size, rotation, codec, HDR and recording time with ffprobe straight from the storage, and makes a JPEG thumbnail and an H.264/AAC preview (at most 1280 pixels and 30 frames per second, HDR tone-mapped, rotation applied). A file that is not a video is marked failed with the reason.
- **Library:** `GET /api/videos` lists the videos; thumbnail and preview are served with byte ranges. The page has two views, Library and System status; the library uploads with progress, lists every video with its state, polls while one is processing, and plays ready videos.
- **Tests:** 130 backend tests and 53 frontend tests. The backend tests run in a database and a bucket of their own (decision 19).
- **Documentation:** the README describes the system as it is; every backend module, class and function has a docstring and a test keeps it so; every frontend module is commented.

Checked against "Done when", from a fresh clone of the branch with all images built without cache, under another Compose project name and with the two published ports moved to 18000 and 18080 by an override file so that the owner's running copy was not disturbed:

- `docker compose up -d --wait` exit 0, five services, `GET /api/health` 200 through both ports.
- `docker compose run --rm backend pytest -q`: 130 passed. Among them `test_an_uploaded_clip_appears_in_the_library_with_duration_thumbnail_and_preview` (uploads a generated clip, finds it in the library API with the right duration, a thumbnail and a preview that ffprobe accepts) and the phone footage tests (HEVC, rotated, variable frame rate).
- `docker compose run --rm frontend-test`: 53 passed; type check clean.
- By hand through the frontend port of the running system: a generated 5 second clip and a phone-style clip (HEVC, rotated 90 degrees, variable frame rate, with a creation time) were each ready a few seconds after upload, the second one as 360x640 with its recording time; thumbnails are JPEG, the preview answers a byte range with 206, and the worker's log shows both jobs.

Not done, and why:

- **Nobody has looked at the page in a browser.** Everything above is tests and requests. The owner's running copy has the new page; please look at it once (upload, list, player, a portrait video).
- An interrupted upload leaves a row "Upload not finished" that cannot be removed from the page; there is no paging beyond the newest 200 videos; a video cannot be deleted. All three are in the README under known limits and in decision 21.
- FastAPI's interactive API page at `/docs` on port 8000 is still switched on. It loads its script from a public CDN when opened in a browser. No video data is involved, but the directive says no cloud services: the owner may want it switched off in job 3.
