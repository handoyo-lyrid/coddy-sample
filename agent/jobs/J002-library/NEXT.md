Written: 2026-11-28T03:44Z by S-20261128-0323
Working tree: branch task/011-video-model, clean, at the commit "011: spec" on top of 4f439d8 (1 of 12 tasks of J002 accepted and merged into job/J002-library; `main` is at 6bd78f6)
Main directive seen: 2026-11-28 (lists Moments; its Updated line still says "by setup"; it says stop and ask after 1 job, and the owner said in conversation on 2026-11-28 to start job 2)
Project directive seen: 2026-11-27

## Do next
1. Dispatch task 011-video-model (`agent/tasks/011-video-model.md`), attempt 1, coder profile `coder-default`, coder session `ses_coddy011videomodel`. There is no dispatcher: follow the skill `coddy-dispatch-coder` section 5, in the foreground, limit 9 minutes. If `agent/run.lock` exists and no `opencode-cli` process is running, the run died: see `SESSIONS.md` "Recover the project".
2. Review it (skill `coddy-review`): files the spec gives complete must be exactly as given; no byte-order marks; rerun every acceptance command. `models.py` and `test_models.py` must be byte-identical to the spec; in `test_migrations.py` only the one assertion and two imports may differ. On accept: commit on the task branch, then `git checkout job/J002-library` and `git merge --ff-only task/011-video-model`.
3. Continue with the task list in `JOB.md`, in order. The design for every task is in `agent/DECISIONS.md` entries 13 to 18. Next is task 012: `backend/app/jobqueue.py` with `enqueue`, `claim`, `succeed`, `fail` (decision 16) and tests, including that two sessions cannot claim the same job.
4. Working method that has held so far: try every unfamiliar fact in scratch before it goes into a spec (a second copy of the repository under another Compose project name gives a separate database and object store); give configuration and test files complete; specify implementation by behaviour; `runMinutes: 9`; tell the coder to use its file tool, write no byte-order mark, and run nothing on the host.
5. The machine limit is 10 tasks per session. End the session with reason `task-limit` after ten accepted tasks, or earlier with `context-limit`.
6. When all tasks are accepted: verify the "Done when" list in `JOB.md` from a fresh clone under another Compose project name, upload one generated clip through the running system (frontend port, then wait for `ready`), close the job, and stop and ask (both directives: the owner reviews each job branch).

## Tried and ruled out
- Everything listed in `agent/jobs/J001-foundation/NEXT.md` still holds (no MinIO, no one-shot migration service, `httpx2` not `httpx`, tests from the built image, no fixed upstream in nginx).
- Tagging an HDR test clip with `-color_trc` and friends alone: libx265 leaves the stream untagged. The tags must also go in `-x265-params`.
- A static ffmpeg build from a third party: ruled out in decision 15.

## Open questions for a human
- none
