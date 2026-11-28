# 004: Database migrations with Alembic and the first migration

## Goal
The database schema is managed by Alembic migrations. The first migration creates the `jobs` table, which later work uses as the background job queue. Migrations are applied automatically when the backend container starts, and the tests apply them before they run.

## Context
- Nothing is installed on the host. Python runs only in containers. Do not run `pip`, `python` or `alembic` on the host.
- `alembic` is already installed in the backend image (it is in `backend/requirements.txt`). Do not change the requirements files.
- `backend/app/config.py` has `get_settings()`, whose `database_url` property is a SQLAlchemy `URL`. `backend/app/db.py` has `get_engine()`. Use them; do not build another database URL.
- Inside the container the working directory is `/app`, which is the `backend/` folder. Alembic and pytest are both started from there, so the path `alembic.ini` and the package name `app` resolve.
- This task defines no ORM models. The migration is written by hand with `op.create_table`.

## Files
Use LF line endings and no byte-order mark in every file. Create and edit files with your file tool, not with shell commands.

### Create `backend/alembic.ini`
Exactly:

```ini
[alembic]
script_location = migrations
prepend_sys_path = .
path_separator = os
```

### Create `backend/migrations/env.py`
Exactly:

```python
from alembic import context
from sqlalchemy import create_engine

from app.config import get_settings

target_metadata = None


def run_migrations_online() -> None:
    engine = create_engine(get_settings().database_url)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    raise RuntimeError("Offline migrations are not supported. Run against a live database.")

run_migrations_online()
```

### Create `backend/migrations/script.py.mako`
This is the template Alembic uses when a person creates a new migration later. Exactly:

```mako
"""${message}

Revision ID: ${up_revision}
Revises: ${down_revision | comma,n}
Create Date: ${create_date}
"""
import sqlalchemy as sa
from alembic import op
${imports if imports else ""}

revision = ${repr(up_revision)}
down_revision = ${repr(down_revision)}
branch_labels = ${repr(branch_labels)}
depends_on = ${repr(depends_on)}


def upgrade() -> None:
    ${upgrades if upgrades else "pass"}


def downgrade() -> None:
    ${downgrades if downgrades else "pass"}
```

### Create `backend/migrations/versions/0001_create_jobs.py`
Module-level names: `revision = "0001"`, `down_revision = None`, `branch_labels = None`, `depends_on = None`. Module docstring first line: `create jobs table`.

`upgrade()` creates the table `jobs` with `op.create_table`, with these columns in this order:

| Column | Type | Null | Server default |
|---|---|---|---|
| `id` | `sa.BigInteger` with `sa.Identity(always=True)`, primary key | no | (identity) |
| `kind` | `sa.Text` | no | none |
| `payload` | `sqlalchemy.dialects.postgresql.JSONB` | no | `sa.text("'{}'::jsonb")` |
| `status` | `sa.Text` | no | `"queued"` |
| `attempts` | `sa.Integer` | no | `"0"` |
| `max_attempts` | `sa.Integer` | no | `"3"` |
| `run_after` | `sa.DateTime(timezone=True)` | no | `sa.func.now()` |
| `locked_at` | `sa.DateTime(timezone=True)` | yes | none |
| `locked_by` | `sa.Text` | yes | none |
| `last_error` | `sa.Text` | yes | none |
| `created_at` | `sa.DateTime(timezone=True)` | no | `sa.func.now()` |
| `updated_at` | `sa.DateTime(timezone=True)` | no | `sa.func.now()` |

Pass each default as `server_default=...`, not `default=...`.

In the same `op.create_table` call add the check constraint `sa.CheckConstraint("status IN ('queued', 'running', 'succeeded', 'failed')", name="ck_jobs_status")`.

After the table, create the index: `op.create_index("ix_jobs_status_run_after", "jobs", ["status", "run_after"])`.

`downgrade()` drops the index with `op.drop_index("ix_jobs_status_run_after", table_name="jobs")` and then drops the table with `op.drop_table("jobs")`.

### Change `backend/Dockerfile`
Replace the last line, the `CMD` line, with exactly:

```dockerfile
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
```

Change nothing else in the Dockerfile.

### Create `backend/tests/conftest.py`
Exactly:

```python
import pytest
from alembic import command
from alembic.config import Config


@pytest.fixture(scope="session", autouse=True)
def apply_migrations() -> None:
    command.upgrade(Config("alembic.ini"), "head")
```

### Create `backend/tests/test_migrations.py`
Use `app.db.get_engine()` for every database access. No test may leave a row behind: open a connection with `with get_engine().connect() as connection:` and never call `commit()`, so everything is rolled back when the block ends. Exactly these five tests:

1. `test_database_is_at_head`: `SELECT version_num FROM alembic_version` returns the single value `"0001"`.
2. `test_jobs_table_has_expected_columns`: the list of column names from `sqlalchemy.inspect(get_engine()).get_columns("jobs")` equals `["id", "kind", "payload", "status", "attempts", "max_attempts", "run_after", "locked_at", "locked_by", "last_error", "created_at", "updated_at"]`.
3. `test_jobs_index_exists`: among `sqlalchemy.inspect(get_engine()).get_indexes("jobs")` there is one whose `"name"` is `"ix_jobs_status_run_after"` and whose `"column_names"` equals `["status", "run_after"]`.
4. `test_jobs_row_gets_defaults`: executing `INSERT INTO jobs (kind) VALUES ('example') RETURNING status, attempts, max_attempts, payload, locked_at, created_at` returns one row where `status == "queued"`, `attempts == 0`, `max_attempts == 3`, `payload == {}`, `locked_at is None` and `created_at is not None`.
5. `test_jobs_status_must_be_known`: executing `INSERT INTO jobs (kind, status) VALUES ('example', 'bogus')` raises `sqlalchemy.exc.IntegrityError` (use `pytest.raises`).

Wrap SQL strings in `sqlalchemy.text(...)`.

Do not change `backend/tests/test_health.py` or `backend/tests/test_database.py`.

## Constraints
- Python 3.13, in the `python:3.13-slim` image only.
- Dependencies allowed: none new.
- Type hints on every function you write. No comments that restate the code.
- Do not change `backend/requirements.in`, `backend/requirements.txt`, `backend/app/`, `compose.yaml` or `.env.example`.
- Do not create or change any file other than the ones named above and your report. In particular do not change `AGENTS.md`, `.vscode/tasks.json` or anything under `agent/` except your report.

## Settings
- runMinutes: 9
- reason: the dispatch skill requires the coder to run in the foreground, and the supervisor's tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order.

- `docker compose build backend`: exit code 0.
- `docker compose run --rm backend pytest -q`: exit code 0, and the last line of output starts with `11 passed`. (Before this task it reports 6 passed.)
- `docker compose run --rm backend alembic downgrade base`: exit code 0. This proves the downgrade works and leaves the database empty for the next command.
- `docker compose up -d --wait`: exit code 0.
- `docker compose exec -T db psql -U moments -d moments -Atc "select version_num from alembic_version"`: prints `0001`. This proves the backend container applied the migrations when it started.
- `docker compose exec -T db psql -U moments -d moments -Atc "select count(*) from jobs"`: prints `0`.
- `docker compose exec -T backend python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/api/health').read().decode())"`: prints exactly `{"status":"ok","checks":{"database":{"status":"ok"}}}`.
- `docker compose down`: exit code 0. Run this last so nothing is left running. Do not add `-v`.
