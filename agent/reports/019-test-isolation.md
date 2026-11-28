## Attempt 1

Status: DONE

### Files changed
- `backend/tests/conftest.py`: replaced wholesale with the spec's version. Sets `POSTGRES_DB=moments_test` and `S3_BUCKET=moments-test` before any import that reads settings; adds `require_test_targets()` (stops with RuntimeError if the tests are pointed at anything else), a session fixture that creates `moments_test` in the `postgres` maintenance database if missing, and makes `_empty_library()` require the test targets before deleting.
- `backend/tests/test_isolation.py`: created, exactly as the spec specifies. Three tests: tests run against `moments_test` (settings and `current_database()`), against the `moments-test` bucket, and the cleanup refuses to run against the application's own database or bucket.

Files verified inside the built image: LF line endings (0 CR), no byte-order mark, pure ASCII.

### Commands run
- `docker compose build backend`: exit code 0. Image `moments-backend` built and tagged.
- `docker compose run --rm backend pytest -q`: exit code 0. Output:
  ```
  ...................................................................... [ 63%]
  ...................................................................... [100%]
  114 passed in 98.46s (0:01:38)
  ```
- `docker compose exec -T db psql -U moments -d postgres -Atc "select count(*) from pg_database where datname = 'moments_test'"`: prints `1`.
- `docker compose exec -T db psql -U moments -d moments_test -Atc "select count(*) from videos"`: prints `0`.

### Notes
- The two named files are the only files changed. Nothing under `backend/app/` was touched; no other test file, `frontend/`, `compose.yaml`, `.env.example`, docs or agent files were changed.
- Tests no longer touch the application's own database or bucket; the cleanup path now refuses to run unless `moments_test` / `moments-test` are in effect.
