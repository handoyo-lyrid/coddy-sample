Written: 2026-11-28T02:17Z by S-20261128-0146
Working tree: branch task/004-migrations, clean, at the commit "004: spec" on top of d0ef753 (tasks 001 to 003 accepted and merged into job/J001-foundation)
Main directive seen: 2026-11-28 (lists Moments at C:\repo\coddy-sample; its Updated line was not changed by the edit)
Project directive seen: 2026-11-27

## Do next
1. Dispatch task 004 (`agent/tasks/004-migrations.md`), attempt 1, coder profile `coder-default`, coder session `ses_coddy004migrations`. There is no dispatcher: follow the skill `coddy-dispatch-coder` section 5, in the foreground, limit 9 minutes. If `agent/run.lock` exists and no `opencode-cli` process is running, the run died: see `SESSIONS.md` "Recover the project".
2. Review it (skill `coddy-review`). Also check every changed file for a byte-order mark (the coder added one in task 003). On accept: commit on the task branch, then `git checkout job/J001-foundation` and `git merge --ff-only task/004-migrations`.
3. Write the spec for task 005 (storage): add `boto3` to `backend/requirements.in` and regenerate the lock; settings `rustfs_access_key` and `rustfs_secret_key` (required), `s3_endpoint_url` default `http://storage:9000`, `s3_bucket` default `moments`, `s3_region` default `us-east-1`; `backend/app/storage.py` with a cached boto3 client (path-style addressing, short timeouts, one attempt), `ensure_bucket()` called at application startup, and `check_storage()` doing a head request on the bucket; `"storage"` added to `health.CHECKS`; tests including the unreachable case. Facts already checked are in decision 1.
4. Then tasks 006 to 008 as listed in `JOB.md`. Before writing the spec for task 006, try a minimal Vite 8, React 19, TypeScript 7 and Vitest 5 project in a scratch container: TypeScript 7 is new to the supervisor.
5. When all tasks are accepted, verify the job's "Done when" list from a fresh clone of the job branch in scratch, set `Status: DONE` in `JOB.md`, and stop and ask: the owner reviews each job branch before the next job starts.

## Tried and ruled out
- The official MinIO images: not pullable. The owner chose RustFS (decision 1). Do not go back to MinIO.
- A one-shot migration service in Compose: ruled out in decision 4.
- `httpx` for the test client: deprecated by Starlette 1.10. Use `httpx2`.

## Open questions for a human
- none
