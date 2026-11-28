Written: 2026-11-28T04:42Z by S-20261128-0323
Working tree: branch job/J002-library, clean, at the commit "J002: session checkpoint" on top of 405884a. Tasks 010 to 019 are accepted and merged into it (10 of 14). `main` is at 6bd78f6 (job J001). No coder running, no `agent/run.lock`.
Main directive seen: 2026-11-28 (lists Moments; its Updated line still says "by setup"; it says stop and ask after 1 job, and the owner said in conversation on 2026-11-28 to start job 2)
Project directive seen: 2026-11-27

## Do next
1. Task 020, the worker service. Write the spec: in `compose.yaml` add a service `worker` after `backend`: `build: ./backend`, `command: ["python", "-m", "app.worker"]`, the same `env_file` pair as the backend, `depends_on` the backend with `condition: service_healthy` (so migrations have run and the bucket exists), no `ports`, no `healthcheck`. Acceptance for the coder: `docker compose config --quiet`; `docker compose build worker`; `docker compose up -d --wait` exit 0; `docker compose ps --format "{{.Service}} {{.State}}"` shows five services running; `docker compose run --rm backend pytest -q` still reports 114 passed (the tests use `moments_test`, so the running worker does not interfere).
2. Review task 020 by using the running system once: generate a clip in a backend container, send it through port 8080 (`POST /api/videos`, `PUT /api/videos/{id}/parts/1`, `POST /api/videos/{id}/complete`), poll `GET /api/videos/{id}` until `ready`, fetch the preview with `Range: bytes=0-1023` and expect 206. This is the first time the real worker container runs a job; `docker compose logs worker` shows it.
3. Task 021, frontend API client: `frontend/src/videos.ts` with the `Video` type (fields of `VideoOut` in `backend/app/schemas.py`), `listVideos()`, and `uploadVideo(file, onProgress)` that calls `POST /api/videos`, cuts the file with `File.slice` into `part_size` pieces, sends each with `PUT` (up to 3 tries per part), then `POST .../complete`; progress is parts sent divided by `part_count`. Tests with a fake `fetch`, given complete in the spec, as in task 007. Try a reference version in a scratch Node container first.
4. Task 022, the library page (decision 18): two views switched by buttons, "Library" first and "System status" (the existing page) second; the library has a file input for uploads with a progress line per file, the list of videos (thumbnail, file name, duration, size, status, error text when failed), a player (`<video controls>` with `preview_url` and the thumbnail as poster) for the selected ready video, and asks for the list again every 3 seconds while any video is `uploading` or `processing`. Tests given complete. Keep it to about five files; split it if the reference version runs over 200 lines for the coder.
5. Task 023, README for job 2: uploading and the library, the worker and its log, five services, the API routes, that tests run in `moments_test` and `moments-test` and never touch the application's data, that the backend image is about 970 MB because of ffmpeg. Also bring the project facts in `AGENTS.md` up to date (supervisor's own edit).
6. Verify the "Done when" list in `JOB.md` from a fresh clone under another Compose project name (stop the main stack first: same ports), with a clean build: `docker compose up -d --wait`, both test commands, and one upload through the running system as in step 2. Close the job (`Status: DONE`, "Outcome"), and stop and ask: both directives say the owner reviews each job branch.

## How the work is done here
- No dispatcher on this machine: the supervisor starts each coder run by hand, in the foreground, limited to 9 minutes (skill `coddy-dispatch-coder` section 5). Coder session names: `ses_coddy` plus the task ID without punctuation.
- Before a spec is written, the supervisor tries a reference version in scratch: a second clone of the repository under another Compose project name has its own database and object store and does not disturb the running stack (ports are only published by `backend` and `frontend`, so run tests there with `docker compose -p <name> run --rm backend pytest -q`). The reference is thrown away; the spec gives test and configuration files complete and describes the implementation by behaviour, and the coder writes it.
- Every spec says: nothing runs on the host; LF, no byte-order mark, ASCII; use the file tool, the shell only as a fallback with a byte check; do not use git on files; other containers may be running, do not run `docker compose down`.
- Review compares given files with the spec byte for byte, reads the coder's own code, and reruns every acceptance command.

## Tried and ruled out
- Everything listed in `agent/jobs/J001-foundation/NEXT.md` still holds (no MinIO, no one-shot migration service, `httpx2` not `httpx`, tests from the built image, no fixed upstream in nginx).
- Tagging an HDR test clip with `-color_trc` and friends alone: libx265 leaves the stream untagged. The tags must also go in `-x265-params`.
- A static ffmpeg build from a third party: ruled out in decision 15.
- Running backend tests against the application's database and bucket: ruled out in decision 19.
- One task for the whole upload API: too large; it became tasks 013 and 014.

## Open questions for a human
- none that block. The project directive still names MinIO and does not grant nginx; decisions 1 and 12 record what the owner chose.
