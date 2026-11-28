from datetime import timedelta
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models import Job

RETRY_DELAY_SECONDS = 30
MAX_ERROR_LENGTH = 2000


def enqueue(session: Session, kind: str, payload: dict[str, Any] | None = None) -> Job:
    job = Job(kind=kind, payload=payload or {})
    session.add(job)
    session.flush()
    return job


def claim(session: Session, worker: str) -> Job | None:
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
    job.status = "succeeded"
    job.locked_at = None
    job.locked_by = None
    job.last_error = None
    session.commit()


def fail(session: Session, job: Job, error: str, retry: bool = True) -> str:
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
    statement = (
        update(Job)
        .where(Job.status == "running")
        .values(status="queued", locked_at=None, locked_by=None)
    )
    result = session.execute(statement)
    session.commit()
    return result.rowcount
