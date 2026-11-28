"""The worker that takes jobs from the queue and runs them."""

import logging
import signal
import socket
import threading

from sqlalchemy.orm import Session, sessionmaker

from app import jobqueue, processing
from app.db import get_session_factory
from app.media import MediaError
from app.models import Job

POLL_SECONDS = 1.0
logger = logging.getLogger("moments.worker")


def give_up(session: Session, job: Job, message: str) -> None:
    """Run the job's kind-specific failure handler, if there is one."""
    handler = processing.FAILURE_HANDLERS.get(job.kind)
    if handler is not None:
        handler(session, job.payload, message)


def run_once(session: Session, worker: str) -> bool:
    """Claim and run at most one job. Returns False when there was nothing to do."""
    job = jobqueue.claim(session, worker)
    if job is None:
        return False
    logger.info("job %s (kind=%s) started", job.id, job.kind)
    handler = processing.HANDLERS.get(job.kind)
    if handler is None:
        jobqueue.fail(session, job, f"unknown job kind: {job.kind}", retry=False)
        logger.info("job %s (kind=%s) finished outcome=failed", job.id, job.kind)
        return True
    try:
        handler(session, job.payload)
    except MediaError as exc:
        # MediaError means the file is not a usable video: do not retry.
        session.rollback()
        jobqueue.fail(session, job, str(exc), retry=False)
        give_up(session, job, str(exc))
        logger.info("job %s (kind=%s) finished outcome=failed", job.id, job.kind)
        return True
    except Exception as exc:
        session.rollback()
        message = f"{type(exc).__name__}: {exc}"
        status = jobqueue.fail(session, job, message)
        if status == "failed":
            give_up(session, job, message)
        logger.info("job %s (kind=%s) finished outcome=%s", job.id, job.kind, status)
        return True
    jobqueue.succeed(session, job)
    logger.info("job %s (kind=%s) finished outcome=succeeded", job.id, job.kind)
    return True


def run_forever(stop: threading.Event, session_factory: sessionmaker[Session], worker: str) -> None:
    """Requeue stranded jobs, then run one job per session until stop is set."""
    with session_factory() as session:
        jobqueue.requeue_running(session)
    while not stop.is_set():
        with session_factory() as session:
            if not run_once(session, worker):
                stop.wait(POLL_SECONDS)


def main() -> None:
    """Configure logging and run the worker until SIGTERM or SIGINT."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    run_forever(stop, get_session_factory(), f"worker-{socket.gethostname()}")


if __name__ == "__main__":
    main()
