Written: 2026-11-28T04:05Z by S-20261128-0323
Working tree: branch task/015-library-api, clean, at the commit "015: spec" on top of c976b4e (5 of 13 tasks of J002 accepted and merged into job/J002-library; `main` is at 6bd78f6)
Main directive seen: 2026-11-28 (lists Moments; its Updated line still says "by setup"; it says stop and ask after 1 job, and the owner said in conversation on 2026-11-28 to start job 2)
Project directive seen: 2026-11-27

## Do next
1. Dispatch task 015-library-api (`agent/tasks/015-library-api.md`), attempt 1, coder profile `coder-default`, coder session `ses_coddy015libraryapi`. There is no dispatcher: follow the skill `coddy-dispatch-coder` section 5, in the foreground, limit 9 minutes. If `agent/run.lock` exists and no `opencode-cli` process is running, the run died: see `SESSIONS.md` "Recover the project".
2. Review it (skill `coddy-review`): files the spec gives complete must be exactly as given; no byte-order marks; rerun every acceptance command. `test_library_api.py` must be identical to the spec; existing routes and schema classes must be unchanged. On accept: commit on the task branch, then `git checkout job/J002-library` and `git merge --ff-only task/015-library-api`.
3. Continue with the task list in `JOB.md`, in order. The design for every task is in `agent/DECISIONS.md` entries 13 to 18. Next is task 016, thumbnail and preview generation (decision 15): two functions in `backend/app/media.py` that take a source (path or URL), a `MediaInfo` and an output path and run ffmpeg; tests on the generated plain, phone-style, HDR and silent clips that check the outputs with ffprobe (size, codec, pixel format, constant frame rate, index at the front, audio present or absent). The ffmpeg commands tried in scratch are in the journal entry that opened this job and in decision 15. Then 017 (processing job and worker loop), 018 (media delivery), 019 (worker service). Five tasks are accepted in this session; the limit is ten.
4. Working method that has held so far: try every unfamiliar fact in scratch before it goes into a spec (a second copy of the repository under another Compose project name gives a separate database and object store); give configuration and test files complete; specify implementation by behaviour; `runMinutes: 9`; tell the coder to use its file tool, write no byte-order mark, and run nothing on the host.
5. The machine limit is 10 tasks per session. End the session with reason `task-limit` after ten accepted tasks, or earlier with `context-limit`.
6. When all tasks are accepted: verify the "Done when" list in `JOB.md` from a fresh clone under another Compose project name, upload one generated clip through the running system (frontend port, then wait for `ready`), close the job, and stop and ask (both directives: the owner reviews each job branch).

## Tried and ruled out
- Everything listed in `agent/jobs/J001-foundation/NEXT.md` still holds (no MinIO, no one-shot migration service, `httpx2` not `httpx`, tests from the built image, no fixed upstream in nginx).
- Tagging an HDR test clip with `-color_trc` and friends alone: libx265 leaves the stream untagged. The tags must also go in `-x265-params`.
- A static ffmpeg build from a third party: ruled out in decision 15.

## Open questions for a human
- none
