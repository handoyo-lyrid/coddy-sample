## Attempt 1

Status: DONE

### Files changed
- `backend/requirements.in`: added one line `boto3` at the end.
- `backend/requirements.txt`: regenerated with `docker compose run --rm backend-lock` (boto3 1.44.13 added); left as generated.
- `backend/app/config.py`: added five settings fields after `postgres_port` (`rustfs_access_key`, `rustfs_secret_key`, `s3_endpoint_url`, `s3_bucket`, `s3_region`); nothing else changed.
- `backend/app/storage.py`: created (`get_s3_client` with `lru_cache`, `ensure_bucket` creating the bucket on 404/NoSuchBucket, `check_storage`); reads settings and calls the client/settings each run.
- `backend/app/health.py`: imported `check_storage`; `CHECKS` now `{"database": check_database, "storage": check_storage}`; nothing else changed.
- `backend/app/main.py`: imported `ensure_bucket`; added `lifespan` (calls `ensure_bucket()`, no catching) and passed it to the app; nothing else changed in `get_health`.
- `backend/tests/conftest.py`: added `ensure_bucket` import and a second session-scoped autouse `prepare_storage` fixture; existing `apply_migrations` unchanged.
- `backend/tests/test_storage.py`: created, with the seven tests specified (idempotent ensure, missing bucket creation, object round trip, health ok, unreachable storage, missing bucket, startup calls ensure_bucket). Not changed: `test_health.py`, `test_database.py`, `test_migrations.py`.

### Commands run
- `docker compose run --rm backend-lock`: exit code 0. `backend/requirements.txt` contains `boto3==1.44.13` and still contains `fastapi==0.165.0` and `sqlalchemy==2.1.9`.
- `docker compose build backend`: exit code 0 (image `moments-backend` built, botocore 1.44.13 installed).
- `docker compose run --rm backend pytest -q`: exit code 0; last line `18 passed in 2.58s`.
- `docker compose up -d --wait`: exit code 0 (db, storage, backend all healthy).
- `docker compose exec -T backend python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/api/health').read().decode())"`: printed exactly `{"status":"ok","checks":{"database":{"status":"ok"},"storage":{"status":"ok"}}}`.
- `docker compose down`: exit code 0.

### Notes
None.
