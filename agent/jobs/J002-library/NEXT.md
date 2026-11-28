Written: 2026-11-28T03:37Z by S-20261128-0323
Working tree: branch task/010-media-probe, clean, at the commit "010: spec and job J002 opened" on top of 6bd78f6 (`main` and `job/J002-library` start there)
Main directive seen: 2026-11-28 (lists Moments; its Updated line still says "by setup"; it says stop and ask after 1 job, and the owner said in conversation on 2026-11-28 to start job 2)
Project directive seen: 2026-11-27

## Do next
1. Dispatch task 010 (`agent/tasks/010-media-probe.md`), attempt 1, coder profile `coder-default`, coder session `ses_coddy010mediaprobe`. There is no dispatcher: follow the skill `coddy-dispatch-coder` section 5, in the foreground, limit 9 minutes. If `agent/run.lock` exists and no `opencode-cli` process is running, the run died: see `SESSIONS.md` "Recover the project".
2. Review it (skill `coddy-review`): the two test files and the Dockerfile must be exactly as the spec gives them; no byte-order marks. On accept: commit on the task branch, then `git checkout job/J002-library` and `git merge --ff-only task/010-media-probe`.
3. Continue with the task list in `JOB.md`, in order. The design for every task is in `agent/DECISIONS.md` entries 13 to 18. Next is task 011: SQLAlchemy models `Video` and `Job` in `backend/app/models.py`, migration `0002_create_videos.py` (columns in decision 14), a session factory and FastAPI dependency in `backend/app/db.py`, and a test that compares the models with the migrated database (`alembic.autogenerate.compare_metadata` must return nothing).
4. Working method that held through job 1: try every unfamiliar fact in scratch before it goes into a spec; give configuration and test files complete; specify implementation by behaviour; `runMinutes: 9`; tell the coder to use its file tool, write no byte-order mark, and run nothing on the host.
5. The machine limit is 10 tasks per session. End the session with reason `task-limit` after ten accepted tasks, or earlier with `context-limit`.

## Tried and ruled out
- Everything listed in `agent/jobs/J001-foundation/NEXT.md` still holds (no MinIO, no one-shot migration service, `httpx2` not `httpx`, tests from the built image, no fixed upstream in nginx).
- Tagging an HDR test clip with `-color_trc` and friends alone: libx265 leaves the stream untagged. The tags must also go in `-x265-params`.
- A static ffmpeg build from a third party: ruled out in decision 15.

## Open questions for a human
- none
