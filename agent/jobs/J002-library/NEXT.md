Written: 2026-11-28T04:52Z by S-20261128-0447
Working tree: branch task/020-worker-service, clean, at the commit "020: spec" on top of 5cc96a9 (10 of 17 tasks of J002 accepted and merged into job/J002-library; `main` is at 6bd78f6)
Main directive seen: 2026-11-28 (lists Moments; its Updated line still says "by setup"; it says stop and ask after 1 job, and the owner said in conversation on 2026-11-28 to start job 2)
Project directive seen: 2026-11-27

## Do next
1. Dispatch task 020-worker-service (`agent/tasks/020-worker-service.md`), attempt 1, coder profile `coder-default`, coder session `ses_coddy020workerservice`. There is no dispatcher: follow the skill `coddy-dispatch-coder` section 5, in the foreground, limit 9 minutes. If `agent/run.lock` exists and no `opencode-cli run` process is running, the run died: see `SESSIONS.md` "Recover the project".
2. Review it (skill `coddy-review`): files the spec gives complete must be exactly as given; check the bytes of every changed file; read the code as the next person would (ground rule G19); rerun every acceptance command. For 020 also run the supervisor's own end-to-end check against the owner's stack: a generated clip through the frontend port until `ready` (the scratch script `tools/upload_check.py` of this session does it from inside a backend container), then delete nothing: uploaded originals are never deleted, so say in the journal that one small test clip is now in the library. On accept: commit on the task branch, then `git checkout job/J002-library` and `git merge --ff-only task/020-worker-service`. On a miss: skill `coddy-coach-coder` before dispatching again.
3. Continue with the task list in `JOB.md`, in the order of the table (the README task 023 runs last). After 020 comes 021, the frontend API client (`frontend/src/videos.ts`, tests with a fake fetch given complete; try a reference in the scratch copy `ref` first).
4. Read `agent/COACHING.md` before writing a spec: it holds the working method. Standing instructions for the coder are in `agent/CODER-GUIDE.md`, so specs no longer repeat them.
5. The machine limit is 10 tasks per session. This session started at 10 accepted tasks; it ends with reason `task-limit` at 20, or earlier with `context-limit`. The project limit is 20 tasks per job without asking; the plan has 17.
6. When all tasks are accepted: verify the "Done when" list in `JOB.md` from a fresh clone under another Compose project name (stop the main stack first: same ports), with a clean build; upload one generated clip through the running system (frontend port, then wait for `ready`); fill in the scorecard in `agent/COACHING.md`; close the job; and stop and ask (both directives: the owner reviews each job branch).

## Tried and ruled out
- Everything listed in `agent/jobs/J001-foundation/NEXT.md` still holds (no MinIO, no one-shot migration service, `httpx2` not `httpx`, tests from the built image, no fixed upstream in nginx).
- Tagging an HDR test clip with `-color_trc` and friends alone: libx265 leaves the stream untagged. The tags must also go in `-x265-params`.
- A static ffmpeg build from a third party: ruled out in decision 15.
- Running backend tests against the application's database and bucket: ruled out in decision 19.
- One task for the whole upload API: too large; it became tasks 013 and 014.

## Open questions for a human
- none that block. The project directive still names MinIO and does not grant nginx; decisions 1 and 12 record what the owner chose.
