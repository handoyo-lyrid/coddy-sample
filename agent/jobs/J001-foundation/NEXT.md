Written: 2026-11-28T03:11Z by S-20261128-0146
Working tree: branch task/008-frontend-image, clean, at the commit "008: spec" on top of 7d664d2 (tasks 001 to 007 accepted and merged into job/J001-foundation)
Main directive seen: 2026-11-28 (lists Moments at C:\repo\coddy-sample; its Updated line was not changed by the edit)
Project directive seen: 2026-11-27

## Do next
1. Dispatch task 008 (`agent/tasks/008-frontend-image.md`), attempt 1, coder profile `coder-default`, coder session `ses_coddy008frontendimage`. There is no dispatcher: follow the skill `coddy-dispatch-coder` section 5, in the foreground, limit 9 minutes. If `agent/run.lock` exists and no `opencode-cli` process is running, the run died: see `SESSIONS.md` "Recover the project".
2. Review it (skill `coddy-review`). Check for byte-order marks, and that no `frontend/node_modules` or `frontend/dist` is left on the host. Also open `http://127.0.0.1:8080/` and check that the built page links its stylesheet. On accept: commit on the task branch, then `git checkout job/J001-foundation` and `git merge --ff-only task/008-frontend-image`.
3. Task 009: README at the repository root: what Moments is, what job 1 delivers, requirements (Docker with Compose), how to start and stop, the two URLs, the four services, configuration through `.env.example` and `.env` (list the variables, including the optional `POSTGRES_HOST`, `POSTGRES_PORT`, `S3_ENDPOINT_URL`, `S3_BUCKET`, `S3_REGION`), how to run the backend and frontend tests, how to regenerate the two lock files, how to add a migration, and the note that data lives in two named volumes. Also bring the project facts in `AGENTS.md` up to date (supervisor's own edit).
4. When all tasks are accepted, verify the job's "Done when" list from a fresh clone of the job branch in scratch (use a different Compose project name so the clone gets fresh volumes, and stop the main stack first because the ports are the same), look at the status page in a browser if a browser tool is available, fill in "Outcome" and set `Status: DONE` in `JOB.md`, and stop and ask: the owner reviews each job branch before the next job starts.

## Tried and ruled out
- The official MinIO images: not pullable. The owner chose RustFS (decision 1). Do not go back to MinIO.
- A one-shot migration service in Compose: ruled out in decision 4.
- `httpx` for the test client: deprecated by Starlette 1.10. Use `httpx2`.
- Running frontend tests from a bind-mounted folder: 48 seconds for one test file on this machine. Run them from the built image.
- A fixed upstream address in nginx: see decision 12.

## Open questions for a human
- none
