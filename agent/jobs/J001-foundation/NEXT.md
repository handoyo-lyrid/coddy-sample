Written: 2026-11-28T03:14Z by S-20261128-0146
Working tree: branch task/009-readme, clean, at the commit "009: spec" on top of 93fa370 (tasks 001 to 008 accepted and merged into job/J001-foundation)
Main directive seen: 2026-11-28 (lists Moments at C:\repo\coddy-sample; its Updated line was not changed by the edit)
Project directive seen: 2026-11-27

## Do next
1. Dispatch task 009 (`agent/tasks/009-readme.md`), attempt 1, coder profile `coder-default`, coder session `ses_coddy009readme`. There is no dispatcher: follow the skill `coddy-dispatch-coder` section 5, in the foreground, limit 9 minutes. If `agent/run.lock` exists and no `opencode-cli` process is running, the run died: see `SESSIONS.md` "Recover the project".
2. Review it (skill `coddy-review`): read the whole README against the spec for invented facts, check it contains no default credential, no byte-order mark, only ASCII. On accept: commit on the task branch, then `git checkout job/J001-foundation` and `git merge --ff-only task/009-readme`.
3. Bring the project facts in `AGENTS.md` up to date (supervisor's own edit, a few lines).
4. Verify the job's "Done when" list from a fresh clone of the job branch in scratch: stop the main stack first (same ports), use a different Compose project name so the clone gets fresh volumes and images, run `docker compose up -d --wait`, `GET /api/health` on 8000 and through 8080, `docker compose run --rm backend pytest -q`, `docker compose run --rm frontend-test`, then remove the clone's containers, volumes and images.
5. Fill in "Outcome" and set `Status: DONE` in `JOB.md`, commit on the job branch, do a final checkpoint, set `State: BLOCKED` with the review request under `Needs human` (both directives say to stop and ask after each job), append the session end line, and report to the owner.

## Tried and ruled out
- The official MinIO images: not pullable. The owner chose RustFS (decision 1). Do not go back to MinIO.
- A one-shot migration service in Compose: ruled out in decision 4.
- `httpx` for the test client: deprecated by Starlette 1.10. Use `httpx2`.
- Running frontend tests from a bind-mounted folder: 48 seconds for one test file on this machine. Run them from the built image.
- A fixed upstream address in nginx: see decision 12.

## Open questions for a human
- none
