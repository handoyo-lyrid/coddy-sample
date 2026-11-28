Written: 2026-11-28T02:10Z by S-20261128-0146
Working tree: branch task/003-database-access, clean, at the commit "003: spec" on top of fdbd2a9 (tasks 001 and 002 accepted and merged into job/J001-foundation)
Main directive seen: 2026-11-28 (lists Moments at C:\repo\coddy-sample; its Updated line was not changed by the edit)
Project directive seen: 2026-11-27

## Do next
1. Dispatch task 003 (`agent/tasks/003-database-access.md`), attempt 1, coder profile `coder-default`, coder session `ses_coddy003databaseaccess`. There is no dispatcher: follow the skill `coddy-dispatch-coder` section 5, in the foreground, limit 9 minutes. If `agent/run.lock` exists and no `opencode-cli` process is running, the run died: see `SESSIONS.md` "Recover the project".
2. Review it (skill `coddy-review`). On accept: commit on the task branch, then `git checkout job/J001-foundation` and `git merge --ff-only task/003-database-access`.
3. Write the spec for task 004 (migrations): `backend/alembic.ini` with `script_location = migrations` and `prepend_sys_path = .`; `backend/migrations/env.py` (online mode only, URL from `get_settings().database_url`); `script.py.mako`; `versions/0001_create_jobs.py` creating the `jobs` table of decision 7 with a reversible downgrade; Dockerfile `CMD` changed to run `alembic upgrade head` and then `exec uvicorn` (decision 4); `backend/tests/conftest.py` applying migrations once per test session; tests for the table's columns, defaults and status check constraint.
4. Then tasks 005 to 008 as listed in `JOB.md`. Task 005 (storage): boto3 client with path-style addressing and region `us-east-1`, credentials from `RUSTFS_ACCESS_KEY` and `RUSTFS_SECRET_KEY`, endpoint default `http://storage:9000`, bucket default `moments` created at startup, `storage` entry in `health.CHECKS` using a head request on the bucket.
5. Before writing the spec for task 006, try a minimal Vite 8, React 19, TypeScript 7 and Vitest 5 project in a scratch container: TypeScript 7 is new to the supervisor.
6. When all tasks are accepted, verify the job's "Done when" list from a fresh clone of the job branch in scratch, set `Status: DONE` in `JOB.md`, and stop and ask: the owner reviews each job branch before the next job starts.

## Tried and ruled out
- The official MinIO images: not pullable. The owner chose RustFS (decision 1). Do not go back to MinIO.
- A one-shot migration service in Compose: ruled out in decision 4.
- `httpx` for the test client: deprecated by Starlette 1.10. Use `httpx2`.

## Open questions for a human
- none
