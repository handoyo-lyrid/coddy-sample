Written: 2026-11-28T02:44Z by S-20261128-0146
Working tree: branch task/007-status-page, clean, at the commit "007: spec" on top of 1453efd (tasks 001 to 006 accepted and merged into job/J001-foundation)
Main directive seen: 2026-11-28 (lists Moments at C:\repo\coddy-sample; its Updated line was not changed by the edit)
Project directive seen: 2026-11-27

## Do next
1. Dispatch task 007 (`agent/tasks/007-status-page.md`), attempt 1, coder profile `coder-default`, coder session `ses_coddy007statuspage`. There is no dispatcher: follow the skill `coddy-dispatch-coder` section 5, in the foreground, limit 9 minutes. If `agent/run.lock` exists and no `opencode-cli` process is running, the run died: see `SESSIONS.md` "Recover the project".
2. Review it (skill `coddy-review`). Check that the two test files are exactly as the spec gives them (G13), that no file has a byte-order mark, and that no `frontend/node_modules` or `frontend/dist` is left on the host. On accept: commit on the task branch, then `git checkout job/J001-foundation` and `git merge --ff-only task/007-status-page`.
3. Task 008 (frontend image): ask the owner first whether nginx may be pulled (see "Open questions"). Then: stages `build` and a runtime stage in `frontend/Dockerfile` (keep the `deps` stage and its `CMD` for `frontend-test`), `/api/` proxied to `backend:8000`, Compose service `frontend` on 127.0.0.1:8080 with a healthcheck, depending on a healthy backend. Try the nginx configuration in scratch first.
4. Task 009: README (how to run, test, configure, regenerate lock files; what each service is). Also bring `AGENTS.md` project facts up to date (supervisor's own edit).
5. When all tasks are accepted, verify the job's "Done when" list from a fresh clone of the job branch in scratch, look at the status page in a browser if a browser tool is available, set `Status: DONE` in `JOB.md`, and stop and ask: the owner reviews each job branch before the next job starts.

## Tried and ruled out
- The official MinIO images: not pullable. The owner chose RustFS (decision 1). Do not go back to MinIO.
- A one-shot migration service in Compose: ruled out in decision 4.
- `httpx` for the test client: deprecated by Starlette 1.10. Use `httpx2`.
- Running frontend tests from a bind-mounted folder: 48 seconds for one test file on this machine. Run them from the built image.

## Open questions for a human
- Task 008: may the frontend be served by `nginx:1.29-alpine`? The project directive's grant covers images for Postgres, MinIO and language runtimes only. The alternative inside the grant is to serve the built files from the Node image.
