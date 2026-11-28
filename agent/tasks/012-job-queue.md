# 012: Job queue functions

## Goal
One module, `backend/app/jobqueue.py`, holds every operation on the `jobs` table: add a job, claim the next one, mark it done, mark it failed with or without a retry, and put stranded jobs back. The upload API will add jobs with it and the worker will run them with it.

## Context
- Nothing is installed on the host. Python runs only in containers. Do not run `pip`, `python` or `node` on the host.
- The `jobs` table and its SQLAlchemy model `Job` already exist (`backend/app/models.py`). Columns used here: `kind`, `payload`, `status` (`queued`, `running`, `succeeded`, `failed`), `attempts`, `max_attempts`, `run_after`, `locked_at`, `locked_by`, `last_error`.
- A database session comes from `get_session_factory()` in `backend/app/db.py`. Every function below takes the session as its first argument and never creates one.
- Who commits, decided and fixed:
  - `enqueue` does **not** commit. The caller adds a job in the same transaction as its other changes and commits once.
  - `claim`, `succeed`, `fail` and `requeue_running` **do** commit before they return.
- Several workers may call `claim` at the same moment. The row must be selected with `FOR UPDATE SKIP LOCKED` (in SQLAlchemy: `.with_for_update(skip_locked=True)`), so a job locked by another transaction is skipped, not waited for.
- The test file below is given complete. It is the definition of done. Do not change it.

## Files
Use LF line endings and no byte-order mark in every file. Create and edit files with your file tool, not with shell commands. Use only ASCII characters.

### Create `backend/app/jobqueue.py`
Module-level constants: `RETRY_DELAY_SECONDS = 30` and `MAX_ERROR_LENGTH = 2000`.

Functions, with exactly these signatures:

- `enqueue(session: Session, kind: str, payload: dict[str, Any] | None = None) -> Job`
  Creates `Job(kind=kind, payload=payload or {})`, adds it to the session, calls `session.flush()` so the job has its `id`, and returns it. Does not commit.

- `claim(session: Session, worker: str) -> Job | None`
  Selects one `Job` with `status == "queued"` and `run_after <= func.now()`, ordered by `run_after` then `id`, `limit(1)`, `with_for_update(skip_locked=True)`.
  If there is none: calls `session.rollback()` and returns `None`.
  Otherwise sets `status = "running"`, adds 1 to `attempts`, sets `locked_at = func.now()` and `locked_by = worker`, commits, and returns the job.

- `succeed(session: Session, job: Job) -> None`
  Sets `status = "succeeded"`, and `locked_at`, `locked_by` and `last_error` to `None`. Commits.

- `fail(session: Session, job: Job, error: str, retry: bool = True) -> str`
  Sets `last_error` to the first `MAX_ERROR_LENGTH` characters of `error`, and `locked_at` and `locked_by` to `None`.
  If `retry` is true and `job.attempts < job.max_attempts`: sets `status = "queued"` and `run_after = func.now() + timedelta(seconds=RETRY_DELAY_SECONDS * job.attempts)`.
  Otherwise sets `status = "failed"`.
  Commits, and returns the job's new status (`"queued"` or `"failed"`).

- `requeue_running(session: Session) -> int`
  With one `UPDATE` statement, sets every job whose status is `running` to `status = "queued"`, `locked_at = None`, `locked_by = None`. It does not change `attempts`. Commits, and returns the number of rows changed.

### Create `backend/tests/test_jobqueue.py`
Exactly:

```python
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone

import pytest
import sqlalchemy
from sqlalchemy.orm import Session

from app import jobqueue
from app.db import get_engine, get_session_factory
from app.models import Job


@pytest.fixture(autouse=True)
def empty_jobs_table() -> Iterator[None]:
    with get_engine().begin() as connection:
        connection.execute(sqlalchemy.text("DELETE FROM jobs"))
    yield
    with get_engine().begin() as connection:
        connection.execute(sqlalchemy.text("DELETE FROM jobs"))


@pytest.fixture
def session() -> Iterator[Session]:
    with get_session_factory()() as session:
        yield session


def add_job(session: Session, kind: str = "example", **values: object) -> Job:
    job = jobqueue.enqueue(session, kind, {"n": 1})
    for name, value in values.items():
        setattr(job, name, value)
    session.commit()
    return job


def reload(job: Job) -> Job:
    with get_session_factory()() as other:
        loaded = other.get(Job, job.id)
        assert loaded is not None
        return loaded


def test_enqueue_adds_a_queued_job_without_committing(session: Session) -> None:
    job = jobqueue.enqueue(session, "example", {"video_id": "abc"})
    assert job.id is not None
    session.rollback()
    with get_engine().connect() as connection:
        assert connection.execute(sqlalchemy.text("SELECT count(*) FROM jobs")).scalar_one() == 0


def test_enqueue_defaults_to_an_empty_payload(session: Session) -> None:
    job = jobqueue.enqueue(session, "example")
    session.commit()
    loaded = reload(job)
    assert (loaded.kind, loaded.status, loaded.attempts, loaded.payload) == ("example", "queued", 0, {})


def test_claim_returns_none_when_nothing_is_queued(session: Session) -> None:
    assert jobqueue.claim(session, "worker-1") is None


def test_claim_marks_the_job_running(session: Session) -> None:
    job = add_job(session)
    claimed = jobqueue.claim(session, "worker-1")
    assert claimed is not None and claimed.id == job.id
    loaded = reload(job)
    assert (loaded.status, loaded.attempts, loaded.locked_by) == ("running", 1, "worker-1")
    assert loaded.locked_at is not None
    assert loaded.payload == {"n": 1}


def test_claim_takes_the_job_that_is_due_first(session: Session) -> None:
    now = datetime.now(timezone.utc)
    later = add_job(session, run_after=now - timedelta(minutes=1))
    earlier = add_job(session, run_after=now - timedelta(minutes=5))
    first = jobqueue.claim(session, "worker-1")
    second = jobqueue.claim(session, "worker-1")
    assert first is not None and second is not None
    assert (first.id, second.id) == (earlier.id, later.id)
    assert jobqueue.claim(session, "worker-1") is None


def test_claim_skips_a_job_that_is_not_due_yet(session: Session) -> None:
    add_job(session, run_after=datetime.now(timezone.utc) + timedelta(hours=1))
    assert jobqueue.claim(session, "worker-1") is None


def test_claim_skips_a_job_another_transaction_has_locked(session: Session) -> None:
    now = datetime.now(timezone.utc)
    locked = add_job(session, run_after=now - timedelta(minutes=5))
    free = add_job(session, run_after=now - timedelta(minutes=1))
    with get_engine().connect() as other:
        other.execute(sqlalchemy.text("SELECT id FROM jobs WHERE id = :id FOR UPDATE"), {"id": locked.id})
        claimed = jobqueue.claim(session, "worker-2")
        other.rollback()
    assert claimed is not None and claimed.id == free.id


def test_succeed_marks_the_job_done(session: Session) -> None:
    add_job(session)
    claimed = jobqueue.claim(session, "worker-1")
    assert claimed is not None
    jobqueue.succeed(session, claimed)
    loaded = reload(claimed)
    assert (loaded.status, loaded.locked_at, loaded.locked_by, loaded.last_error) == ("succeeded", None, None, None)


def test_fail_puts_the_job_back_with_a_delay(session: Session) -> None:
    add_job(session)
    claimed = jobqueue.claim(session, "worker-1")
    assert claimed is not None
    assert jobqueue.fail(session, claimed, "boom") == "queued"
    loaded = reload(claimed)
    assert (loaded.status, loaded.attempts, loaded.last_error, loaded.locked_by) == ("queued", 1, "boom", None)
    delay = (loaded.run_after - datetime.now(timezone.utc)).total_seconds()
    assert 20 < delay <= 30
    assert jobqueue.claim(session, "worker-1") is None


def test_fail_gives_up_after_the_last_attempt(session: Session) -> None:
    add_job(session, max_attempts=1)
    claimed = jobqueue.claim(session, "worker-1")
    assert claimed is not None
    assert jobqueue.fail(session, claimed, "boom") == "failed"
    assert reload(claimed).status == "failed"


def test_fail_without_retry_gives_up_at_once(session: Session) -> None:
    add_job(session)
    claimed = jobqueue.claim(session, "worker-1")
    assert claimed is not None
    assert jobqueue.fail(session, claimed, "not a video", retry=False) == "failed"
    loaded = reload(claimed)
    assert (loaded.status, loaded.last_error) == ("failed", "not a video")


def test_fail_shortens_a_very_long_error(session: Session) -> None:
    add_job(session)
    claimed = jobqueue.claim(session, "worker-1")
    assert claimed is not None
    jobqueue.fail(session, claimed, "x" * 5000)
    assert len(reload(claimed).last_error or "") == 2000


def test_requeue_running_puts_running_jobs_back(session: Session) -> None:
    add_job(session)
    add_job(session)
    claimed = jobqueue.claim(session, "worker-1")
    assert claimed is not None
    assert jobqueue.requeue_running(session) == 1
    loaded = reload(claimed)
    assert (loaded.status, loaded.locked_by, loaded.attempts) == ("queued", None, 1)
```

## Examples
A job that fails on its first attempt, with the default `max_attempts` of 3:

```
before:  status=running  attempts=1
fail(session, job, "boom") returns "queued"
after:   status=queued   attempts=1  last_error="boom"  run_after = now + 30 seconds
```

The same call when `attempts` already equals `max_attempts` returns `"failed"`, and so does any call with `retry=False`.

## Constraints
- Python 3.13. No new dependency; do not change `backend/requirements.in` or `backend/requirements.txt`.
- Use the SQLAlchemy ORM and `select`/`update` constructs. No raw SQL strings in `jobqueue.py`.
- Type hints on every function you write. No comments that restate the code.
- Do not change the test file after creating it. If you believe a test is wrong, say so in your report and stop.
- Do not create or change any file other than the two named above and your report. In particular do not change `backend/app/models.py`, `backend/app/db.py`, other tests, migrations, `compose.yaml`, `frontend/`, `README.md`, `AGENTS.md`, `.vscode/tasks.json` or anything under `agent/` except your report.

## Settings
- runMinutes: 9
- reason: the dispatch skill requires the coder to run in the foreground, and the supervisor's tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order. Other containers of this project may already be running; leave them as they are and do not run `docker compose down`.

- `docker compose build backend`: exit code 0.
- `docker compose run --rm backend pytest -q`: exit code 0, and the last line of output starts with `45 passed`. (Before this task it reports 32 passed.)
- `docker compose exec -T db psql -U moments -d moments -Atc "select count(*) from jobs"`: prints `0`. The tests clean up after themselves.
