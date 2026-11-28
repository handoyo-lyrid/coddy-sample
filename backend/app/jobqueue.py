"""The job queue: background jobs are rows in the jobs table of the database."""
from datetime import timedelta
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models import Job

# A failed job waits this many seconds, times the number of attempts made so far, before it is tried again:
# 30 seconds after the first failure, 60 after the second.
RETRY_DELAY_SECONDS = 30
# A job's last error is cut to this many characters, so a long error text cannot fill the table.
MAX_ERROR_LENGTH = 2000


def enqueue(session: Session, kind: str, payload: dict[str, Any] | None = None) -> Job:
    """Add a job of the given kind, with a JSON payload, to the queue and return it.

    Does not commit: the caller commits, so the job appears in the same transaction as the change
    that caused it (a video becomes "processing" and its job exists, or neither).
    """
    job = Job(kind=kind, payload=payload or {})
    session.add(job)
    session.flush()
    return job


def claim(session: Session, worker: str) -> Job | None:
    """Take the oldest queued job that is due and return it.

    Marks it "running" for the named worker, counts the attempt, and commits. Returns None when no
    job is due. FOR UPDATE SKIP LOCKED lets several workers claim at the same moment without taking
    the same job and without waiting for each other.
    """
    statement = (
        select(Job)
        .where(Job.status == "queued", Job.run_after <= func.now())
        .order_by(Job.run_after, Job.id)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    job = session.execute(statement).scalar_one_or_none()
    if job is None:
        session.rollback()
        return None
    job.status = "running"
    job.attempts = job.attempts + 1
    job.locked_at = func.now()
    job.locked_by = worker
    session.commit()
    return job


def succeed(session: Session, job: Job) -> None:
    """Mark the job "succeeded", clear its lock and its last error, and commit."""
    job.status = "succeeded"
    job.locked_at = None
    job.locked_by = None
    job.last_error = None
    session.commit()


def fail(session: Session, job: Job, error: str, retry: bool = True) -> str:
    """Record the error and release the job, then commit.

    With retry true and attempts left, the job goes back to "queued" and is due again after
    RETRY_DELAY_SECONDS times the attempts made; otherwise it is "failed" for good. Returns the
    job's new status, "queued" or "failed".
    """
    job.last_error = error[:MAX_ERROR_LENGTH]
    job.locked_at = None
    job.locked_by = None
    if retry and job.attempts < job.max_attempts:
        job.status = "queued"
        job.run_after = func.now() + timedelta(seconds=RETRY_DELAY_SECONDS * job.attempts)
    else:
        job.status = "failed"
    session.commit()
    return job.status


def requeue_running(session: Session) -> int:
    """Put every "running" job back into the queue, commit, and return how many there were.

    The worker calls it when it starts: there is one worker, so a job still marked "running" at that
    moment was left behind by a worker that died.
    """
    statement = (
        update(Job)
        .where(Job.status == "running")
        .values(status="queued", locked_at=None, locked_by=None)
    )
    result = session.execute(statement)
    session.commit()
    return result.rowcount
