Written: 2026-11-28T02:36Z by S-20261128-0146
Working tree: branch task/006-frontend-toolchain, clean, at the commit "006: spec" on top of bc78088 (tasks 001 to 005 accepted and merged into job/J001-foundation)
Main directive seen: 2026-11-28 (lists Moments at C:\repo\coddy-sample; its Updated line was not changed by the edit)
Project directive seen: 2026-11-27

## Do next
1. Dispatch task 006 (`agent/tasks/006-frontend-toolchain.md`), attempt 1, coder profile `coder-default`, coder session `ses_coddy006frontendtoolchain`. There is no dispatcher: follow the skill `coddy-dispatch-coder` section 5, in the foreground, limit 9 minutes. If `agent/run.lock` exists and no `opencode-cli` process is running, the run died: see `SESSIONS.md` "Recover the project".
2. Review it (skill `coddy-review`). Also check every changed file for a byte-order mark, and that no `frontend/node_modules` or `frontend/dist` is left on the host. On accept: commit on the task branch, then `git checkout job/J001-foundation` and `git merge --ff-only task/006-frontend-toolchain`.
3. Task 007 (status page): `frontend/src/health.ts` with a function that fetches `/api/health` and always returns three rows (backend, database, storage), each `ok`, `error` or `unknown` (decision 5: a failed or unreadable response means backend `error` and the other two `unknown`); `App.tsx` shows the rows, loads on mount, refreshes every 10 seconds and has a "Check again" button; tests with a fake fetch.
4. Task 008 (frontend image): ask the owner first whether nginx may be pulled (see "Open questions"). Then: a second and third stage in `frontend/Dockerfile` (build, then runtime), `/api/` proxied to `backend:8000`, Compose service `frontend` on 127.0.0.1:8080 with a healthcheck, depending on a healthy backend.
5. Task 009: README (how to run, test, configure, regenerate lock files; what each service is).
6. When all tasks are accepted, verify the job's "Done when" list from a fresh clone of the job branch in scratch, set `Status: DONE` in `JOB.md`, and stop and ask: the owner reviews each job branch before the next job starts.

## Tried and ruled out
- The official MinIO images: not pullable. The owner chose RustFS (decision 1). Do not go back to MinIO.
- A one-shot migration service in Compose: ruled out in decision 4.
- `httpx` for the test client: deprecated by Starlette 1.10. Use `httpx2`.
- Running frontend tests from a bind-mounted folder: 48 seconds for one test file on this machine. Run them from the built image.

## Open questions for a human
- Task 008: may the frontend be served by `nginx:1.29-alpine`? The project directive's grant covers images for Postgres, MinIO and language runtimes only. The alternative inside the grant is to serve the built files from the Node image.
