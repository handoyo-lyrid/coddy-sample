# 003: Database access and the database health check

## Goal
The backend reads its database settings from environment variables, can open a connection to Postgres, and reports the database in `GET /api/health`. After this task the endpoint answers `{"status":"ok","checks":{"database":{"status":"ok"}}}` when Postgres is reachable, and HTTP 503 when it is not.

## Context
- Nothing is installed on the host. Python runs only in containers. Do not run `pip` or `python` on the host.
- `backend/app/health.py` has a dictionary `CHECKS` that maps a check name to a function. A check takes no arguments, returns `None`, and raises an exception when the thing it checks is not reachable. `run_checks()` turns an exception into `{"status": "error", "detail": "<exception class name>"}`. Do not change `run_checks`.
- The backend container already receives these environment variables from `.env.example`: `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`. Inside the Compose network the database host name is `db` and the port is `5432`.
- Database access is synchronous: SQLAlchemy 2 with the psycopg 3 driver. The SQLAlchemy driver name is `postgresql+psycopg`.
- This task creates no tables and no migrations. That is the next task.

## Files
Use LF line endings in every file.

### Change `backend/requirements.in`
Add four lines after the existing four, so the file is exactly:

```
fastapi
uvicorn
pytest
httpx2
sqlalchemy
psycopg[binary]
alembic
pydantic-settings
```

### Regenerate `backend/requirements.txt`
Do not edit it by hand. Run:

```
docker compose run --rm backend-lock
```

Leave the file exactly as generated. The versions that were already pinned must stay the same (pip-compile keeps existing pins).

### Create `backend/app/config.py`
- Class `Settings(pydantic_settings.BaseSettings)` with `model_config = SettingsConfigDict(extra="ignore")` and these fields, in this order:
  - `postgres_user: str` (required, no default)
  - `postgres_password: str` (required, no default)
  - `postgres_db: str` (required, no default)
  - `postgres_host: str = "db"`
  - `postgres_port: int = 5432`
- A read-only property on `Settings`: `database_url`, return type `sqlalchemy.engine.URL`, built with `URL.create(drivername="postgresql+psycopg", username=self.postgres_user, password=self.postgres_password, host=self.postgres_host, port=self.postgres_port, database=self.postgres_db)`. Do not build the URL by joining strings.
- Function `get_settings() -> Settings`, decorated with `functools.lru_cache`, that returns `Settings()`.

pydantic-settings reads each field from the environment variable of the same name in upper case, for example `postgres_user` from `POSTGRES_USER`. Do not set `env_prefix` and do not read a `.env` file from Python.

### Create `backend/app/db.py`
- Function `get_engine() -> sqlalchemy.engine.Engine`, decorated with `functools.lru_cache`, that returns `create_engine(get_settings().database_url, pool_pre_ping=True, connect_args={"connect_timeout": 3})`.
- Function `check_database() -> None` that opens a connection with `with get_engine().connect() as connection:` and executes `text("SELECT 1")`. It must call `get_engine()` each time it runs (do not store the engine in a module-level variable), so that tests can replace `get_engine`.

### Change `backend/app/health.py`
- Add the import `from app.db import check_database`.
- Change the dictionary so that it starts with one entry: `CHECKS: dict[str, Callable[[], None]] = {"database": check_database}`.
- Change nothing else in this file.

### Create `backend/tests/test_database.py`
Use `fastapi.testclient.TestClient` on `app.main.app`. Exactly these three tests:

1. `test_check_database_passes`: calling `app.db.check_database()` returns `None` and raises nothing.
2. `test_health_reports_database_ok`: `GET /api/health` returns status 200, and `response.json()["checks"]["database"]` equals `{"status": "ok"}`.
3. `test_health_reports_database_error_when_unreachable`: use pytest's `monkeypatch` fixture to replace `app.db.get_engine` with a function that returns an engine for a port where nothing listens:

   ```python
   unreachable = create_engine(
       URL.create(drivername="postgresql+psycopg", username="nobody", password="nothing", host="127.0.0.1", port=1, database="nothing"),
       connect_args={"connect_timeout": 3},
   )
   monkeypatch.setattr(db, "get_engine", lambda: unreachable)
   ```

   Then `GET /api/health` returns status 503, `response.json()["status"]` equals `"degraded"`, `response.json()["checks"]["database"]` equals `{"status": "error", "detail": "OperationalError"}`, and the string `nothing` is not in `response.text`.

Do not change `backend/tests/test_health.py`.

## Examples
Database reachable:

```
GET /api/health
200
{"status":"ok","checks":{"database":{"status":"ok"}}}
```

Database not reachable:

```
GET /api/health
503
{"status":"degraded","checks":{"database":{"status":"error","detail":"OperationalError"}}}
```

## Constraints
- Python 3.13, in the `python:3.13-slim` image only.
- Dependencies allowed: the four added to `backend/requirements.in` above. No others.
- Type hints on every function you write. No comments that restate the code.
- Do not print or log the database password or the database URL anywhere.
- Do not create tables, models, Alembic files or a session factory. Do not change `backend/Dockerfile`, `backend/app/main.py`, `compose.yaml` or `.env.example`.
- Do not create or change any file other than the ones named above and your report. In particular do not change `AGENTS.md`, `.vscode/tasks.json` or anything under `agent/` except your report.

## Settings
- runMinutes: 9
- reason: the dispatch skill requires the coder to run in the foreground, and the supervisor's tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order.

- `docker compose run --rm backend-lock`: exit code 0. Afterwards `backend/requirements.txt` contains lines that start with `sqlalchemy==`, `psycopg==`, `psycopg-binary==`, `alembic==` and `pydantic-settings==`, and still contains the line `fastapi==0.165.0`.
- `docker compose build backend`: exit code 0.
- `docker compose run --rm backend pytest -q`: exit code 0, and the last line of output starts with `6 passed`. (Before this task it reports 3 passed.)
- `docker compose up -d --wait`: exit code 0.
- `docker compose exec -T backend python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/api/health').read().decode())"`: prints exactly `{"status":"ok","checks":{"database":{"status":"ok"}}}`.
- `docker compose down`: exit code 0. Run this last so nothing is left running. Do not add `-v`.
