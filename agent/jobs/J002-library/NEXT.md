Written: 2026-11-28T05:11Z by S-20261128-0447
Working tree: branch task/020-worker-service at the commit "020: run log and block" on top of f10e6b8 ("020: spec"). Clean. 10 of 17 tasks of J002 accepted and merged into job/J002-library (5cc96a9); `main` is at 6bd78f6. No coder running, no `agent/run.lock`.
Main directive seen: 2026-11-28 (lists Moments; its Updated line still says "by setup"; it says stop and ask after 1 job, and the owner said in conversation on 2026-11-28 to start job 2)
Project directive seen: 2026-11-27

## Do next
1. No longer blocked: the owner said on 2026-11-28 (about 04:58Z) that the limit is raised and to try the coder again. If a run ends with the same error again, stop and ask again. Background: the coder's model key was over its spending limit (1.00 US dollar per 24 hours; error `ExceededBudget: Key over 24h budget` at 2026-11-28T04:53Z). Do not dispatch until the owner says the budget is raised or has reset, or gives another instruction. Do not do the coder's tasks yourself to get around it (S2) unless the owner says so.
2. Dispatch task 020 (`agent/tasks/020-worker-service.md`) as attempt 3 in a fresh coder session, `ses_coddy020workerservicea3`. Attempt 1 was ended by the spending limit and attempt 2 came back BLOCKED because the coder could not call its editing tool (see `agent/COACHING.md`, "Diagnoses"); neither counts as a retry. The guide now gives the coder a shell pattern for writing files, and the spec ends with a review note that says so.
3. Review 020 (skill `coddy-review`), and run the supervisor's own end-to-end check: a generated clip through the frontend port until `ready`, thumbnail 200, preview with `Range: bytes=0-1023` gives 206, `docker compose logs worker` shows the job. The session S-20261128-0447 did exactly this in a scratch copy and it worked (script: start a backend container with `docker compose run --rm -T backend python`, generate a clip with ffmpeg, then `POST /api/videos`, `PUT .../parts/1`, `POST .../complete`, poll `GET /api/videos/{id}`). A clip uploaded to the owner's stack stays in their library, because originals are never deleted: say so in the report, or run the check in a scratch copy under another Compose project name with the ports moved by an override file (`ports: !override`).
4. Continue with the task list in `JOB.md`, in the order of the table: 021 frontend API client (`frontend/src/videos.ts`: `Video` type with the fields of `VideoOut` in `backend/app/schemas.py`, `listVideos()`, `uploadVideo(file, onProgress)` with `File.slice` and up to 3 tries per part; tests with a fake fetch given complete), 022 library page (decision 18), 024 to 026 documentation of the older backend modules (see "Approach" in `JOB.md`; idea for 024: a test `backend/tests/test_documentation.py` that walks `backend/app/*.py` with `ast` and fails for a module, class or function without a docstring, with a set of modules not yet covered that tasks 025 and 026 empty; in review, compare the syntax trees with docstrings removed to prove that behaviour did not change), then 023 README (five services, the worker and its log, `docker compose build backend worker` after a code change, the API routes, test database and bucket, image size). Update the project facts in `AGENTS.md` (supervisor's own edit).
5. Read `agent/COACHING.md` before writing a spec. Standing instructions for the coder are in `agent/CODER-GUIDE.md`.
6. Limits: 10 tasks per session (machine), 20 tasks per job without asking (project; the plan has 17).
7. When all tasks are accepted: verify the "Done when" list in `JOB.md` from a fresh clone under another Compose project name (stop the main stack first, or move the ports with an override file), with a clean build; fill in the scorecard in `agent/COACHING.md`; close the job; stop and ask (the owner reviews each job branch).

## Tried and ruled out
- Everything listed in `agent/jobs/J001-foundation/NEXT.md` still holds (no MinIO, no one-shot migration service, `httpx2` not `httpx`, tests from the built image, no fixed upstream in nginx).
- Tagging an HDR test clip with `-color_trc` and friends alone: libx265 leaves the stream untagged. The tags must also go in `-x265-params`.
- A static ffmpeg build from a third party: ruled out in decision 15.
- Running backend tests against the application's database and bucket: ruled out in decision 19.
- One task for the whole upload API: too large; it became tasks 013 and 014.
- Giving the worker service the backend's image name instead of its own `build`: ties `compose.yaml` to the project name and breaks a second copy under another name.
- Retrying a coder run after `ExceededBudget`: it cannot succeed until the budget changes, and it is the owner's money.

## Open questions for a human
- none that block. The owner raised the coder key's budget on 2026-11-28. The project directive still names MinIO and does not grant nginx; decisions 1 and 12 record what the owner chose.
