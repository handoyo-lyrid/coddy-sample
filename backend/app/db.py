"""The database engine, sessions, and the database health check."""
import functools
from collections.abc import Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings


@functools.lru_cache
def get_engine() -> Engine:
    """Return the one database engine of this process.

    pool_pre_ping replaces a connection that the database has closed instead of failing a request
    with it. The connect timeout of 3 seconds keeps the health check quick when the database is down.
    """
    return create_engine(
        get_settings().database_url,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 3},
    )


def check_database() -> None:
    """Run SELECT 1.

    Raises whatever the driver raises when the database cannot be reached. Used by the health
    check.
    """
    with get_engine().connect() as connection:
        connection.execute(text("SELECT 1"))


@functools.lru_cache
def get_session_factory() -> sessionmaker[Session]:
    """Return the one session factory of this process.

    expire_on_commit=False keeps objects readable after a commit, because request handlers
    return them after committing.
    """
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


def get_session() -> Iterator[Session]:
    """FastAPI dependency: yield a session for one request and close it afterwards.

    It does not commit; the handler commits when it has changed something.
    """
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()
