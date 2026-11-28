Written: 2026-11-28T02:21Z by S-20261128-0146
Working tree: branch task/005-storage, clean, at the commit "005: spec" on top of 4fd8002 (tasks 001 to 004 accepted and merged into job/J001-foundation)
Main directive seen: 2026-11-28 (lists Moments at C:\repo\coddy-sample; its Updated line was not changed by the edit)
Project directive seen: 2026-11-27

## Do next
1. Dispatch task 005 (`agent/tasks/005-storage.md`), attempt 1, coder profile `coder-default`, coder session `ses_coddy005storage`. There is no dispatcher: follow the skill `coddy-dispatch-coder` section 5, in the foreground, limit 9 minutes. If `agent/run.lock` exists and no `opencode-cli` process is running, the run died: see `SESSIONS.md` "Recover the project".
2. Review it (skill `coddy-review`). Also check every changed file for a byte-order mark. On accept: commit on the task branch, then `git checkout job/J001-foundation` and `git merge --ff-only task/005-storage`.
3. Before writing the spec for task 006 (frontend app), try a minimal Vite 8, React 19, TypeScript 7 and Vitest 5 project in a scratch container: TypeScript 7 is new to the supervisor. Versions seen on 2026-11-28: react 19.3.1, react-dom 19.3.1, vite 8.4.0, @vitejs/plugin-react 6.3.0, typescript 7.0.2, vitest 5.1.2, jsdom 31.0.1, @testing-library/react 16.3.3, @testing-library/jest-dom 8.0.0, @testing-library/dom 10.4.2, @types/react 19.3.3, @types/react-dom 19.3.0.
4. Task 006: `frontend/` with a status page that fetches `/api/health` and shows backend, database and storage as ok, error or unknown (decision 5), with tests; a `frontend-lock` helper service for `package-lock.json` (decision 8). Task 007: multi-stage `frontend/Dockerfile` (node build stage, nginx runtime), nginx config proxying `/api/` to `backend:8000`, Compose services `frontend` on 127.0.0.1:8080 and `frontend-test` (decision 4). Task 008: README.
5. When all tasks are accepted, verify the job's "Done when" list from a fresh clone of the job branch in scratch, set `Status: DONE` in `JOB.md`, and stop and ask: the owner reviews each job branch before the next job starts.

## Tried and ruled out
- The official MinIO images: not pullable. The owner chose RustFS (decision 1). Do not go back to MinIO.
- A one-shot migration service in Compose: ruled out in decision 4.
- `httpx` for the test client: deprecated by Starlette 1.10. Use `httpx2`.

## Open questions for a human
- none
