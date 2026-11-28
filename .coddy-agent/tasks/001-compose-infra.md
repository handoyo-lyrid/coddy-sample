# 001: Postgres and RustFS in Docker Compose

## Goal
`docker compose up -d --wait` starts a Postgres database and a RustFS object store, both with healthchecks and persistent volumes. This is the base that the backend and frontend services are added to in later tasks.

## Context
- The repository has no application code yet. You are creating the first four project files.
- RustFS is an S3-compatible object store. Its image contains `curl`, it serves `GET /health/ready` on port 9000, and it stores data in `/data`.
- The `postgres:18` image keeps its data under `/var/lib/postgresql/18/docker`, so the volume is mounted at `/var/lib/postgresql`, not at `/var/lib/postgresql/data`.
- Configuration design: every service loads `.env.example` first, then an optional `.env` that overrides it. `compose.yaml` must not contain any `${...}` interpolation and must not contain any user name or password.
- The values in `.env.example` are placeholders for local use, not real secrets. Copy them exactly as written below.

## Files
Create these four files in the repository root with exactly the content shown. Use LF line endings. Indent YAML with two spaces, no tabs.

- `compose.yaml`:

  ```yaml
  name: moments

  services:
    db:
      image: postgres:18
      env_file:
        - .env.example
        - path: .env
          required: false
      volumes:
        - db-data:/var/lib/postgresql
      healthcheck:
        test: ["CMD-SHELL", "pg_isready -U \"$$POSTGRES_USER\" -d \"$$POSTGRES_DB\""]
        interval: 5s
        timeout: 5s
        retries: 20
        start_period: 10s

    storage:
      image: rustfs/rustfs:1.0.7
      env_file:
        - .env.example
        - path: .env
          required: false
      environment:
        RUSTFS_OBS_LOG_DIRECTORY: ""
      volumes:
        - storage-data:/data
      healthcheck:
        test: ["CMD", "curl", "-fsS", "-o", "/dev/null", "http://127.0.0.1:9000/health/ready"]
        interval: 5s
        timeout: 5s
        retries: 20
        start_period: 10s

  volumes:
    db-data:
    storage-data:
  ```

  The `$$` in the `db` healthcheck is intentional: it stops Compose from interpolating, so the variable is read inside the container.

- `.env.example`:

  ```
  # Moments configuration. Safe defaults for local use only.
  # Docker Compose loads this file first, then .env if it exists.
  # To change a value, copy this file to .env and edit the copy. Never commit .env.

  # Postgres
  POSTGRES_USER=moments
  POSTGRES_PASSWORD=moments-local-only
  POSTGRES_DB=moments

  # Object storage (RustFS)
  RUSTFS_ACCESS_KEY=moments
  RUSTFS_SECRET_KEY=moments-local-only
  ```

- `.gitignore`:

  ```
  .env
  node_modules/
  dist/
  __pycache__/
  *.pyc
  .pytest_cache/
  .venv/
  ```

- `.gitattributes`:

  ```
  * text=auto eol=lf
  ```

## Constraints
- Docker Compose v2 file format, as shown. No `version:` key.
- Dependencies allowed: the two container images named above, `postgres:18` and `rustfs/rustfs:1.0.7`. No others.
- Do not publish any ports (no `ports:` key in this task).
- Do not create a `.env` file.
- Do not create or change any file other than the four named above and your report. In particular do not change `AGENTS.md`, `.vscode/tasks.json` or anything under `agent/`.

## Settings
- runMinutes: 9
- reason: the dispatch skill requires the coder to run in the foreground, and the supervisor's tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order.

- `docker compose config --quiet`: exit code 0 and no output. (Before this task it fails, because there is no compose file.)
- `docker compose up -d --wait`: exit code 0. The first run may take a few minutes while images download.
- `docker compose ps --format "{{.Service}} {{.Health}}"`: prints exactly two lines, `db healthy` and `storage healthy`, in either order.
- `docker compose exec -T db psql -U moments -d moments -Atc "select 1"`: prints `1`, exit code 0.
- `docker compose exec -T storage curl -fsS -o /dev/null http://127.0.0.1:9000/health/ready`: exit code 0.
- `docker compose down`: exit code 0. Run this last so nothing is left running. Do not add `-v`.
