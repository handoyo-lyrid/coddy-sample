# 009: README

## Goal
A `README.md` at the repository root that lets a person who has only Docker start Moments, see that it works, run the tests, and find their way around. Every command and fact in it is given below and has been checked; the task is to write it up clearly.

## Context
- You create one file. You change no code and run no containers except for the acceptance commands, which only read the file.
- Write for a person who is new to the project and comfortable with a terminal. Plain, direct sentences. No marketing language, no emoji, no badges.
- Use only the facts in this spec. Do not add commands, options, URLs, version numbers or features that are not written here. If something seems to be missing, say so in your report; do not fill the gap.

## Files
Use LF line endings and no byte-order mark. Create the file with your file tool, not with shell commands. Use only ASCII characters.

### Create `README.md`
Markdown, with the sections below in this order and with these exact headings. Under each heading, write up the facts listed. Commands go in fenced code blocks, one command per line, exactly as written here.

#### `# Moments`
- Moments is a self-hosted web app that takes raw holiday videos, suggests the moments worth sharing, and lets a person review, trim and export them as short clips.
- It runs entirely on your own machine. It is for a single user, has no accounts, and listens on localhost only. Nothing is sent anywhere: there is no telemetry and no cloud service.
- Current state: this is the foundation. All four parts start and talk to each other, and the web page shows a status page. Uploading and working with videos comes in later work.

#### `## Requirements`
- Docker with Docker Compose v2. Developed with Docker 29.9 and Compose 5.7.
- Nothing else needs to be installed. Python, Node, Postgres and the object store all run in containers.
- Ports 8000 and 8080 must be free on 127.0.0.1.

#### `## Run it`
- Start everything:

  ```
  docker compose up -d --wait
  ```

  The first start builds the images and can take a few minutes. The command returns when all four services are healthy.
- Open `http://127.0.0.1:8080/` in a browser. The status page shows three rows, Backend, Database and Object storage, each marked OK, Error or Unknown. It refreshes every 10 seconds.
- Stop everything:

  ```
  docker compose down
  ```

- Data is kept in two Docker volumes, `moments_db-data` and `moments_storage-data`, and survives `docker compose down`. The command `docker compose down -v` also deletes these volumes and with them all data.

#### `## Services`
A table with the columns Service, Image, What it does:

| Service | Image | What it does |
|---|---|---|
| `db` | `postgres:18` | The database. Not reachable from outside Docker. |
| `storage` | `rustfs/rustfs:1.0.7` | S3-compatible object storage for video files. Not reachable from outside Docker. |
| `backend` | built from `backend/` (Python 3.13, FastAPI) | The API, on `http://127.0.0.1:8000`. Applies database migrations and creates its storage bucket when it starts. |
| `frontend` | built from `frontend/` (React, served by nginx) | The web page, on `http://127.0.0.1:8080`. Passes requests under `/api/` on to the backend. |

#### `## Health check`
- `GET /api/health` reports whether the backend can reach the database and the object storage. It is available at `http://127.0.0.1:8000/api/health` and, through the frontend, at `http://127.0.0.1:8080/api/health`.
- When everything is reachable it answers with HTTP 200 and:

  ```json
  {"status":"ok","checks":{"database":{"status":"ok"},"storage":{"status":"ok"}}}
  ```

- When something is not reachable it answers with HTTP 503, `"status":"degraded"`, and the failing check carries an error name, for example:

  ```json
  {"status":"degraded","checks":{"database":{"status":"ok"},"storage":{"status":"error","detail":"EndpointConnectionError"}}}
  ```

#### `## Configuration`
- All configuration is environment variables. Docker Compose loads `.env.example` first and then `.env` if it exists, so the app runs without any setup.
- To change a value, copy `.env.example` to `.env` and edit the copy. `.env` is ignored by git; never commit it.
- The values in `.env.example` are defaults for local use only.
- A table with the columns Variable, Default, Meaning:

| Variable | Default | Meaning |
|---|---|---|
| `POSTGRES_USER` | set in `.env.example` | Database user |
| `POSTGRES_PASSWORD` | set in `.env.example` | Database password |
| `POSTGRES_DB` | set in `.env.example` | Database name |
| `RUSTFS_ACCESS_KEY` | set in `.env.example` | Object storage access key |
| `RUSTFS_SECRET_KEY` | set in `.env.example` | Object storage secret key |
| `POSTGRES_HOST` | `db` | Database host as seen by the backend |
| `POSTGRES_PORT` | `5432` | Database port |
| `S3_ENDPOINT_URL` | `http://storage:9000` | Object storage endpoint as seen by the backend |
| `S3_BUCKET` | `moments` | Bucket the app stores its files in |
| `S3_REGION` | `us-east-1` | Region name sent to the object storage |

- Do not copy the actual user names, passwords or keys from `.env.example` into the README.
- Postgres reads its user, password and database name only when its volume is first created. Changing them later does not change an existing database.

#### `## Tests`
- Backend tests (they start the database and the object storage if needed, and run against the real services):

  ```
  docker compose run --rm backend pytest -q
  ```

- Frontend tests and type check:

  ```
  docker compose run --rm frontend-test
  docker compose run --rm frontend-test npm run typecheck
  ```

- The tests run from the built images, not from the folders on disk. After changing code, rebuild before testing:

  ```
  docker compose build backend frontend frontend-test
  ```

#### `## Dependencies`
- Backend: direct dependencies are listed in `backend/requirements.in`. The complete pinned set is `backend/requirements.txt`, which is generated, not edited by hand. After changing `requirements.in`:

  ```
  docker compose run --rm backend-lock
  ```

- Frontend: dependencies are listed with exact versions in `frontend/package.json`. After changing it, regenerate `frontend/package-lock.json`:

  ```
  docker compose run --rm frontend-lock
  ```

- Rebuild the images afterwards.

#### `## Database migrations`
- Migrations are Alembic files in `backend/migrations/versions/`. The backend applies them every time it starts, and the tests apply them before they run.
- To add one, create a new file in that folder that follows `0001_create_jobs.py`: give it a new `revision`, set `down_revision` to the previous revision, and write `upgrade()` and `downgrade()`. Then rebuild the backend image.

#### `## Layout`
A fenced code block showing this tree:

```
compose.yaml          all services
.env.example          default configuration
backend/
  app/                the API (FastAPI)
  migrations/         database migrations (Alembic)
  tests/              backend tests (pytest)
  requirements.in     direct dependencies
  requirements.txt    generated lock file
frontend/
  src/                the web page (React, TypeScript)
  nginx.conf          serves the page and proxies /api/
  package.json        dependencies
  package-lock.json   generated lock file
agent/                records of the agents that build this project
```

## Constraints
- Markdown only. No HTML tags, no images, no table of contents.
- Keep it under 200 lines.
- Do not create or change any file other than `README.md` and your report. In particular do not change `AGENTS.md`, `.env.example`, `compose.yaml` or anything under `agent/` except your report.

## Settings
- runMinutes: 9
- reason: the dispatch skill requires the coder to run in the foreground, and the supervisor's tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root. Each prints `README.md:` followed by a count; the count must be at least 1 and the exit code 0. (Before this task they fail, because the file does not exist.)

- `git grep --no-index -c "docker compose up -d --wait" -- README.md`
- `git grep --no-index -c "docker compose run --rm backend pytest -q" -- README.md`
- `git grep --no-index -c "docker compose run --rm frontend-test" -- README.md`
- `git grep --no-index -c "http://127.0.0.1:8080/" -- README.md`
- `git grep --no-index -c "docker compose run --rm backend-lock" -- README.md`
- `git grep --no-index -c "S3_ENDPOINT_URL" -- README.md`

And this one must find nothing:

- `git grep --no-index -c "moments-local-only" -- README.md`: prints nothing, exit code 1. This proves no default password or key was copied into the README.
