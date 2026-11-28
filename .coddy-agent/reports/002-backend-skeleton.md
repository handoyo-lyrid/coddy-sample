## Attempt 1

Status: DONE

### Files changed
- backend/requirements.in: created, with `fastapi`, `uvicorn`, `pytest`, `httpx2`.
- backend/requirements.txt: created via `docker compose run --rm backend-lock` (left exactly as generated). Contains `fastapi==0.165.0` and `httpx2==2.16.2`.
- backend/Dockerfile: created (python:3.13-slim, non-root user 10001, uvicorn entrypoint).
- backend/.dockerignore: created.
- backend/pytest.ini: created.
- backend/app/__init__.py: created, empty.
- backend/app/health.py: created, with module-level `CHECKS: dict[str, Callable[[], None]] = {}` and `run_checks() -> dict[str, dict[str, str]]` that reads the module-level `CHECKS` each call, catches any exception, and records `{"status": "ok"}` or `{"status": "error", "detail": <exception class name>}`.
- backend/app/main.py: created, with `app = FastAPI(title="Moments")` and a plain `def get_health` route on `GET /api/health` returning `JSONResponse` with status 200 `{"status": "ok", "checks": {...}}` or 503 `{"status": "degraded", "checks": {...}}`.
- backend/tests/test_health.py: created, with the three specified tests using `fastapi.testclient.TestClient` on `app.main.app` and `monkeypatch` to replace `health.CHECKS`.
- compose.yaml: added `backend` and `backend-lock` services between `storage` and `volumes:`, nothing else changed.

### Commands run
- `docker compose run --rm backend-lock`: exit 0; `backend/requirements.txt` was generated and contains lines starting with `fastapi==` (`fastapi==0.165.0`) and `httpx2==` (`httpx2==2.16.2`).
- `docker compose build backend`: exit 0 (`Image moments-backend Built`).
- `docker compose run --rm backend pytest -q`: exit 0; last line: `3 passed in 1.21s`.
- `docker compose up -d --wait`: exit 0; `moments-backend-1` Healthy.
- `docker compose exec -T backend python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/api/health').read().decode())"`: prints `{"status":"ok","checks":{}}`.
- `docker compose port backend 8000`: prints `127.0.0.1:8000`.
- `docker compose exec -T backend id -u`: prints `10001`.
- `docker compose down`: exit 0.

### Notes
- `docker compose run --rm backend-lock` produced no per-command output (both pip and pip-compile run with `--quiet`), but `backend/requirements.txt` was regenerated in place and verified above.
- Acceptance command `docker compose run --rm backend pytest -q` also starts the `db` and `storage` dependency services; they started and became healthy, then the pytest container ran and exited.
- No files besides the ones named in the spec, or the report, were changed.
