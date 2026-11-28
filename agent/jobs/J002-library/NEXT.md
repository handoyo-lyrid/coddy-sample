Written: 2026-11-28T04:11Z by S-20261128-0323
Working tree: branch task/016-media-transform, clean, at the commit "016: spec" on top of c027229 (6 of 13 tasks of J002 accepted and merged into job/J002-library; `main` is at 6bd78f6)
Main directive seen: 2026-11-28 (lists Moments; its Updated line still says "by setup"; it says stop and ask after 1 job, and the owner said in conversation on 2026-11-28 to start job 2)
Project directive seen: 2026-11-27

## Do next
1. Dispatch task 016-media-transform (`agent/tasks/016-media-transform.md`), attempt 1, coder profile `coder-default`, coder session `ses_coddy016mediatransform`. There is no dispatcher: follow the skill `coddy-dispatch-coder` section 5, in the foreground, limit 9 minutes. If `agent/run.lock` exists and no `opencode-cli` process is running, the run died: see `SESSIONS.md` "Recover the project".
2. Review it (skill `coddy-review`): files the spec gives complete must be exactly as given; no byte-order marks; rerun every acceptance command. `test_media_transform.py` must be identical to the spec, `clips.py` may gain only `make_large_clip`, and the ffmpeg argument lists in `media.py` must match the spec exactly. On accept: commit on the task branch, then `git checkout job/J002-library` and `git merge --ff-only task/016-media-transform`.
3. Continue with the task list in `JOB.md`, in order. The design for every task is in `agent/DECISIONS.md` entries 13 to 18. Next is task 017, the processing job and worker loop: `backend/app/processing.py` with a handler for `process_video` (presigned URL for the original, `probe`, `make_thumbnail` and `make_preview` into a temporary folder, upload to `thumbnails/{id}.jpg` and `previews/{id}.mp4`, fill in the row, status `ready`; `MediaError` fails the video at once with its message, anything else is retried through `jobqueue.fail` and the video fails when attempts run out) and `backend/app/worker.py` with `run_once(session_factory, worker)` and a `main()` loop that requeues running jobs at start and polls every second. Its end-to-end test is the job's "Done when" test: upload a generated clip through the API, run the worker once, find it `ready` in the library API with the right duration; a second test does the same with the phone-style clip. Then 018 (media delivery), 019 (worker service). Six tasks are accepted in this session; the limit is ten.
4. Working method that has held so far: try every unfamiliar fact in scratch before it goes into a spec (a second copy of the repository under another Compose project name gives a separate database and object store); give configuration and test files complete; specify implementation by behaviour; `runMinutes: 9`; tell the coder to use its file tool, write no byte-order mark, and run nothing on the host.
5. The machine limit is 10 tasks per session. End the session with reason `task-limit` after ten accepted tasks, or earlier with `context-limit`.
6. When all tasks are accepted: verify the "Done when" list in `JOB.md` from a fresh clone under another Compose project name, upload one generated clip through the running system (frontend port, then wait for `ready`), close the job, and stop and ask (both directives: the owner reviews each job branch).

## Tried and ruled out
- Everything listed in `agent/jobs/J001-foundation/NEXT.md` still holds (no MinIO, no one-shot migration service, `httpx2` not `httpx`, tests from the built image, no fixed upstream in nginx).
- Tagging an HDR test clip with `-color_trc` and friends alone: libx265 leaves the stream untagged. The tags must also go in `-x265-params`.
- A static ffmpeg build from a third party: ruled out in decision 15.

## Open questions for a human
- none
