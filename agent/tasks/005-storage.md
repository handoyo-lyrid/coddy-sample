# 005: Object storage access and the storage health check

## Goal
The backend can talk to the object store over the S3 API, creates its bucket when the application starts, and reports the store in `GET /api/health`. After this task the endpoint answers `{"status":"ok","checks":{"database":{"status":"ok"},"storage":{"status":"ok"}}}` when both are reachable.

## Context
- Nothing is installed on the host. Python runs only in containers. Do not run `pip` or `python` on the host.
- The object store is RustFS, an S3-compatible server, running as the Compose service `storage`. Inside the Compose network its S3 endpoint is `http://storage:9000`.
- The backend container already receives the store's credentials in the environment variables `RUSTFS_ACCESS_KEY` and `RUSTFS_SECRET_KEY` (from `.env.example`). The backend reads them from those same names.
- The app uses one bucket. A head request on a bucket that does not exist raises `botocore.exceptions.ClientError` whose `response["Error"]["Code"]` is `"404"`. A store that cannot be reached raises `botocore.exceptions.EndpointConnectionError`.
- `backend/app/health.py` has the dictionary `CHECKS`; a check is a function with no arguments that raises when the thing it checks is not usable. Do not change `run_checks`.
- Tests that use `TestClient(app)` without a `with` block do not run the application's startup code. That is why the test setup below creates the bucket itself.

## Files
Use LF line endings and no byte-order mark in every file. Create and edit files with your file tool, not with shell commands.

### Change `backend/requirements.in`
Add one line at the end, so the file is exactly:

```
fastapi
uvicorn
pytest
httpx2
sqlalchemy
psycopg[binary]
alembic
pydantic-settings
boto3
```

### Regenerate `backend/requirements.txt`
Do not edit it by hand. Run:

```
docker compose run --rm backend-lock
```

Leave the file exactly as generated.

### Change `backend/app/config.py`
Add five fields to `Settings`, after `postgres_port`, in this order:

- `rustfs_access_key: str` (required, no default)
- `rustfs_secret_key: str` (required, no default)
- `s3_endpoint_url: str = "http://storage:9000"`
- `s3_bucket: str = "moments"`
- `s3_region: str = "us-east-1"`

Change nothing else in this file.

### Create `backend/app/storage.py`
Import `get_settings` with `from app.config import get_settings`, so that tests can replace `storage.get_settings`.

- Function `get_s3_client() -> botocore.client.BaseClient`, decorated with `functools.lru_cache`. It reads `settings = get_settings()` and returns:

  ```python
  boto3.client(
      "s3",
      endpoint_url=settings.s3_endpoint_url,
      aws_access_key_id=settings.rustfs_access_key,
      aws_secret_access_key=settings.rustfs_secret_key,
      region_name=settings.s3_region,
      config=Config(
          s3={"addressing_style": "path"},
          connect_timeout=3,
          read_timeout=5,
          retries={"total_max_attempts": 1},
      ),
  )
  ```

  `Config` is `botocore.config.Config`.

- Function `ensure_bucket() -> None`. It makes a head request on the bucket named `get_settings().s3_bucket` with `get_s3_client().head_bucket(Bucket=...)`. If that raises `ClientError` with `exc.response["Error"]["Code"]` equal to `"404"` or `"NoSuchBucket"`, it creates the bucket with `create_bucket(Bucket=...)`. Any other exception is not caught.

- Function `check_storage() -> None`. It makes a head request on the bucket named `get_settings().s3_bucket` and catches nothing.

Both functions must call `get_s3_client()` and `get_settings()` each time they run (no module-level client or bucket variable).

### Change `backend/app/health.py`
- Add the import `from app.storage import check_storage`.
- Change the dictionary to: `CHECKS: dict[str, Callable[[], None]] = {"database": check_database, "storage": check_storage}`.
- Change nothing else in this file.

### Change `backend/app/main.py`
- Add the import `from app.storage import ensure_bucket`.
- Add a lifespan function and pass it to the app:

  ```python
  @asynccontextmanager
  async def lifespan(app: FastAPI) -> AsyncIterator[None]:
      ensure_bucket()
      yield


  app = FastAPI(title="Moments", lifespan=lifespan)
  ```

  `asynccontextmanager` comes from `contextlib` and `AsyncIterator` from `collections.abc`. If the store cannot be reached at startup the exception is not caught: the application must fail to start.
- Change nothing in `get_health`.

### Change `backend/tests/conftest.py`
Add a second session-scoped, autouse fixture after the existing one, and its import:

```python
from app.storage import ensure_bucket


@pytest.fixture(scope="session", autouse=True)
def prepare_storage() -> None:
    ensure_bucket()
```

Keep the existing `apply_migrations` fixture unchanged.

### Create `backend/tests/test_storage.py`
Import the modules as `import app.main as main` and `import app.storage as storage`. Exactly these seven tests:

1. `test_ensure_bucket_is_idempotent`: call `storage.ensure_bucket()` twice. Neither call raises. Then `storage.get_s3_client().head_bucket(Bucket=storage.get_settings().s3_bucket)` does not raise.
2. `test_ensure_bucket_creates_missing_bucket`: make a new name `name = f"moments-test-{uuid.uuid4().hex[:8]}"`. Replace the settings so that only the bucket name differs: `changed = storage.get_settings().model_copy(update={"s3_bucket": name})` then `monkeypatch.setattr(storage, "get_settings", lambda: changed)`. Call `storage.ensure_bucket()`. Assert `storage.get_s3_client().head_bucket(Bucket=name)` does not raise. In a `finally` block delete the bucket with `storage.get_s3_client().delete_bucket(Bucket=name)`.
3. `test_object_round_trip`: with `key = f"tests/{uuid.uuid4().hex}.txt"` and the real bucket, `put_object(Bucket=..., Key=key, Body=b"hello")`, then `get_object(Bucket=..., Key=key)["Body"].read()` equals `b"hello"`. In a `finally` block delete the object with `delete_object(Bucket=..., Key=key)`.
4. `test_health_reports_storage_ok`: `GET /api/health` returns status 200, and `response.json()` equals `{"status": "ok", "checks": {"database": {"status": "ok"}, "storage": {"status": "ok"}}}`.
5. `test_health_reports_storage_error_when_unreachable`: build a client for a port where nothing listens, with the same `Config` as in `get_s3_client`, `endpoint_url="http://127.0.0.1:1"`, `aws_access_key_id="nobody"`, `aws_secret_access_key="nothing"`, `region_name="us-east-1"`. Replace the client with `monkeypatch.setattr(storage, "get_s3_client", lambda: unreachable)`. Then `GET /api/health` returns status 503, `response.json()["status"]` equals `"degraded"`, `response.json()["checks"]["storage"]` equals `{"status": "error", "detail": "EndpointConnectionError"}`, and `response.json()["checks"]["database"]` equals `{"status": "ok"}`.
6. `test_health_reports_storage_error_when_bucket_missing`: replace the settings as in test 2 with a new name that is never created. Then `GET /api/health` returns status 503 and `response.json()["checks"]["storage"]` equals `{"status": "error", "detail": "ClientError"}`.
7. `test_startup_calls_ensure_bucket`: `calls: list[int] = []`, then `monkeypatch.setattr(main, "ensure_bucket", lambda: calls.append(1))`, then `with TestClient(main.app): pass`. Assert `calls == [1]`.

Tests 4, 5 and 6 use `TestClient(main.app)` without a `with` block.

Do not change `backend/tests/test_health.py`, `backend/tests/test_database.py` or `backend/tests/test_migrations.py`.

## Examples
Both reachable:

```
GET /api/health
200
{"status":"ok","checks":{"database":{"status":"ok"},"storage":{"status":"ok"}}}
```

Store not reachable:

```
GET /api/health
503
{"status":"degraded","checks":{"database":{"status":"ok"},"storage":{"status":"error","detail":"EndpointConnectionError"}}}
```

## Constraints
- Python 3.13, in the `python:3.13-slim` image only.
- Dependencies allowed: `boto3`. No others.
- Type hints on every function you write. No comments that restate the code.
- Do not print or log the access key or the secret key anywhere.
- Do not add upload, download or listing endpoints. Do not change `backend/Dockerfile`, `backend/app/db.py`, `backend/migrations/`, `compose.yaml` or `.env.example`.
- Do not create or change any file other than the ones named above and your report. In particular do not change `AGENTS.md`, `.vscode/tasks.json` or anything under `agent/` except your report.

## Settings
- runMinutes: 9
- reason: the dispatch skill requires the coder to run in the foreground, and the supervisor's tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order.

- `docker compose run --rm backend-lock`: exit code 0. Afterwards `backend/requirements.txt` contains a line that starts with `boto3==` and still contains the lines `fastapi==0.165.0` and `sqlalchemy==2.1.9`.
- `docker compose build backend`: exit code 0.
- `docker compose run --rm backend pytest -q`: exit code 0, and the last line of output starts with `18 passed`. (Before this task it reports 11 passed.)
- `docker compose up -d --wait`: exit code 0.
- `docker compose exec -T backend python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/api/health').read().decode())"`: prints exactly `{"status":"ok","checks":{"database":{"status":"ok"},"storage":{"status":"ok"}}}`.
- `docker compose down`: exit code 0. Run this last so nothing is left running. Do not add `-v`.
