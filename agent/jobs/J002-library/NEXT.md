Written: 2026-11-28T04:35Z by S-20261128-0323
Working tree: branch task/019-test-isolation, clean, at the commit "019: spec" on top of 82a80b9 (9 of 14 tasks of J002 accepted and merged into job/J002-library; `main` is at 6bd78f6)
Main directive seen: 2026-11-28 (lists Moments; its Updated line still says "by setup"; it says stop and ask after 1 job, and the owner said in conversation on 2026-11-28 to start job 2)
Project directive seen: 2026-11-27

## Do next
1. Dispatch task 019-test-isolation (`agent/tasks/019-test-isolation.md`), attempt 1, coder profile `coder-default`, coder session `ses_coddy019testisolation`. There is no dispatcher: follow the skill `coddy-dispatch-coder` section 5, in the foreground, limit 9 minutes. If `agent/run.lock` exists and no `opencode-cli` process is running, the run died: see `SESSIONS.md` "Recover the project".
2. Review it (skill `coddy-review`): files the spec gives complete must be exactly as given; no byte-order marks; rerun every acceptance command. both files must be identical to the spec; no file under `backend/app/` may change; after the run the database `moments_test` exists and its `videos` table is empty. On accept: commit on the task branch, then `git checkout job/J002-library` and `git merge --ff-only task/019-test-isolation`.
3. Continue with the task list in `JOB.md`, in order. The design for every task is in `agent/DECISIONS.md` entries 13 to 18. After task 019 this session has ten accepted tasks and ends with reason `task-limit`. The next session starts at task 020, the worker service: in `compose.yaml` a service `worker` built from `./backend` with the command `["python", "-m", "app.worker"]`, the same `env_file` pair as the backend, `depends_on` the backend with `condition: service_healthy` (so migrations have run and the bucket exists), no ports and no healthcheck. Review it by bringing the stack up and uploading a generated clip through port 8080 (`POST /api/videos`, `PUT` the part, `POST` complete), then polling `GET /api/videos/{id}` until `ready` and fetching the preview with a range. Then 021: `frontend/src/videos.ts` (list, upload in parts with `File.slice` and up to 3 tries per part, progress callback) with tests on a fake fetch. Then 022: the library view (upload control with progress, list with thumbnail, name, duration, size, status, a player for the selected video, polling every 3 seconds while anything is uploading or processing) and the two-view navigation of decision 18. Then 023: README for job 2 (upload and library, the worker, tests now use `moments_test` and `moments-test`, five services). Then verify and close the job.
4. Working method that has held so far: try every unfamiliar fact in scratch before it goes into a spec (a second copy of the repository under another Compose project name gives a separate database and object store); give configuration and test files complete; specify implementation by behaviour; `runMinutes: 9`; tell the coder to use its file tool, write no byte-order mark, and run nothing on the host.
5. The machine limit is 10 tasks per session. End the session with reason `task-limit` after ten accepted tasks, or earlier with `context-limit`.
6. When all tasks are accepted: verify the "Done when" list in `JOB.md` from a fresh clone under another Compose project name, upload one generated clip through the running system (frontend port, then wait for `ready`), close the job, and stop and ask (both directives: the owner reviews each job branch).

## Tried and ruled out
- Everything listed in `agent/jobs/J001-foundation/NEXT.md` still holds (no MinIO, no one-shot migration service, `httpx2` not `httpx`, tests from the built image, no fixed upstream in nginx).
- Tagging an HDR test clip with `-color_trc` and friends alone: libx265 leaves the stream untagged. The tags must also go in `-x265-params`.
- A static ffmpeg build from a third party: ruled out in decision 15.

## Open questions for a human
- none
