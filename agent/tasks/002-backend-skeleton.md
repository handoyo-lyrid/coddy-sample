# 002: Backend skeleton with a health endpoint

## Goal
A FastAPI backend that runs as the `backend` service in Docker Compose and answers `GET /api/health`. It has a pinned lock file and tests that run in the container. Later tasks plug the database and storage checks into the health endpoint, so the way checks are registered is fixed here.

## Context
- `compose.yaml` already has two services, `db` and `storage`. You add two more to it and change nothing else in it.
- Nothing is installed on the host. Python runs only in containers. Do not run `pip` or `python` on the host.
- The health endpoint runs every function registered in a dictionary named `CHECKS`. In this task the dictionary stays empty. A check is a function that takes no arguments, returns nothing, and raises an exception when the thing it checks is not reachable.
- Response shape, decided and fixed:
  - Every check passes (or there are none): HTTP 200, body `{"status": "ok", "checks": {...}}`.
  - Any check fails: HTTP 503, body `{"status": "degraded", "checks": {...}}`.
  - In `checks`, each key is a check name. A passing check has the value `{"status": "ok"}`. A failing check has the value `{"status": "error", "detail": "<name of the exception class>"}`. The exception message must never appear in the response.

## Files
Use LF line endings in every file.

### Create `backend/requirements.in`
Exactly:

```
fastapi
uvicorn
pytest
httpx2
```

### Create `backend/requirements.txt`
Do not write this file by hand. After you have changed `compose.yaml` (below), generate it with:

```
docker compose run --rm backend-lock
```

It must then contain pinned lines such as `fastapi==<version>`. Leave it exactly as generated.

### Create `backend/Dockerfile`
Exactly:

```dockerfile
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt ./
RUN pip install --root-user-action=ignore -r requirements.txt

COPY . .

RUN useradd --create-home --uid 10001 moments
USER moments

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Create `backend/.dockerignore`
Exactly:

```
__pycache__/
*.pyc
.pytest_cache/
.venv/
```

### Create `backend/pytest.ini`
Exactly:

```ini
[pytest]
testpaths = tests
pythonpath = .
addopts = -p no:cacheprovider
```

### Create `backend/app/__init__.py`
An empty file.

### Create `backend/app/health.py`
- A module-level dictionary: `CHECKS: dict[str, Callable[[], None]] = {}` (import `Callable` from `collections.abc`).
- A function `run_checks() -> dict[str, dict[str, str]]` that:
  - loops over `CHECKS.items()` in order, reading the module-level name `CHECKS` each time it is called (do not copy the dictionary at import time);
  - calls each check inside `try`;
  - on success stores `{"status": "ok"}` under the check's name;
  - on any `Exception` stores `{"status": "error", "detail": type(exc).__name__}` under the check's name;
  - returns the dictionary of results.

### Create `backend/app/main.py`
- `from app import health` (import the module, not the function, so tests can replace `health.CHECKS`).
- `app = FastAPI(title="Moments")`.
- One route, `GET /api/health`, implemented by a plain `def` function named `get_health` (not `async def`). It calls `health.run_checks()`, and returns a `fastapi.responses.JSONResponse` with the status code and body described under Context.

### Create `backend/tests/test_health.py`
Use `fastapi.testclient.TestClient` on `app.main.app`, and pytest's `monkeypatch` fixture to replace the dictionary: `monkeypatch.setattr(health, "CHECKS", {...})`. Exactly these three tests:

1. `test_health_ok_with_no_checks`: with `CHECKS` set to `{}`, `GET /api/health` returns status 200 and JSON equal to `{"status": "ok", "checks": {}}`.
2. `test_health_reports_passing_check`: with `CHECKS` set to `{"example": <function that returns None>}`, the response has status 200 and JSON equal to `{"status": "ok", "checks": {"example": {"status": "ok"}}}`.
3. `test_health_reports_failing_check`: with `CHECKS` set to `{"example": <function that raises ConnectionError("secret text")>, "other": <function that returns None>}`, the response has status 503, JSON equal to `{"status": "degraded", "checks": {"example": {"status": "error", "detail": "ConnectionError"}, "other": {"status": "ok"}}}`, and the string `secret text` is not in `response.text`.

Do not create `backend/tests/__init__.py`.

### Change `compose.yaml`
Add these two services under `services:`, after the `storage` service and before the top-level `volumes:` key. Indent them like the existing services. Do not change the `db` service, the `storage` service or the `volumes:` section.

```yaml
  backend:
    build: ./backend
    env_file:
      - .env.example
      - path: .env
        required: false
    depends_on:
      db:
        condition: service_healthy
      storage:
        condition: service_healthy
    ports:
      - "127.0.0.1:8000:8000"
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)"]
      interval: 5s
      timeout: 5s
      retries: 20
      start_period: 10s

  backend-lock:
    profiles: ["tools"]
    image: python:3.13-slim
    working_dir: /work
    volumes:
      - ./backend:/work
    command: ["sh", "-c", "pip install --quiet --root-user-action=ignore --disable-pip-version-check pip-tools==7.7.0 && pip-compile --quiet --strip-extras --no-header --output-file requirements.txt requirements.in"]
```

## Examples
With no checks registered:

```
GET /api/health
200
{"status":"ok","checks":{}}
```

With one failing and one passing check:

```
GET /api/health
503
{"status":"degraded","checks":{"example":{"status":"error","detail":"ConnectionError"},"other":{"status":"ok"}}}
```

## Constraints
- Python 3.13, in the `python:3.13-slim` image only.
- Dependencies allowed: exactly the four in `backend/requirements.in`, plus `pip-tools==7.7.0` inside the `backend-lock` container. No others.
- Type hints on every function you write. No comments that restate the code.
- Do not add CORS, logging configuration, settings, database or storage code. Those are later tasks.
- Do not create or change any file other than the ones named above and your report. In particular do not change `.env.example`, `.gitignore`, `.gitattributes`, `AGENTS.md`, `.vscode/tasks.json` or anything under `agent/`.

## Settings
- runMinutes: 9
- reason: the dispatch skill requires the coder to run in the foreground, and the supervisor's tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order.

- `docker compose run --rm backend-lock`: exit code 0. Afterwards `backend/requirements.txt` exists and contains a line that starts with `fastapi==` and a line that starts with `httpx2==`.
- `docker compose build backend`: exit code 0.
- `docker compose run --rm backend pytest -q`: exit code 0, and the last line of output starts with `3 passed`. (Before this task it fails, because there is no `backend` service.)
- `docker compose up -d --wait`: exit code 0.
- `docker compose exec -T backend python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/api/health').read().decode())"`: prints exactly `{"status":"ok","checks":{}}`.
- `docker compose port backend 8000`: prints `127.0.0.1:8000`.
- `docker compose exec -T backend id -u`: prints `10001`.
- `docker compose down`: exit code 0. Run this last so nothing is left running. Do not add `-v`.
