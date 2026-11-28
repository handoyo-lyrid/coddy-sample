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
