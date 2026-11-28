## Attempt 1

Status: DONE

### Files changed
- `backend/alembic.ini`: created (Alembic config, `script_location = migrations`).
- `backend/migrations/env.py`: created (online migrations only, uses `app.config.get_settings()`).
- `backend/migrations/script.py.mako`: created.
- `backend/migrations/versions/0001_create_jobs.py`: created (first migration; creates `jobs` with the specified columns, `ck_jobs_status` check constraint, and `ix_jobs_status_run_after` index; downgrade drops index then table).
- `backend/Dockerfile`: replaced the `CMD` line with the version that runs `alembic upgrade head` before `exec uvicorn ...`.
- `backend/tests/conftest.py`: created (session-scoped autouse fixture applying migrations).
- `backend/tests/test_migrations.py`: created (five tests: head version, expected columns, index existence, server defaults, status constraint).

### Commands run
- `docker compose build backend`: exit code 0 (image `moments-backend` built).
- `docker compose run --rm backend pytest -q`: exit code 0; last line `11 passed in 1.53s`.
- `docker compose run --rm backend alembic downgrade base`: exit code 0.
- `docker compose up -d --wait`: exit code 0 (backend healthy).
- `docker compose exec -T db psql -U moments -d moments -Atc "select version_num from alembic_version"`: printed `0001`.
- `docker compose exec -T db psql -U moments -d moments -Atc "select count(*) from jobs"`: printed `0`.
- `docker compose exec -T backend python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/api/health').read().decode())"`: printed `{"status":"ok","checks":{"database":{"status":"ok"}}}`.
- `docker compose down`: exit code 0.

### Notes
None.
