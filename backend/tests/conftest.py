import pytest
from alembic import command
from alembic.config import Config

from app.storage import ensure_bucket


@pytest.fixture(scope="session", autouse=True)
def apply_migrations() -> None:
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture(scope="session", autouse=True)
def prepare_storage() -> None:
    ensure_bucket()
