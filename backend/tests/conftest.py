"""The setup all backend tests share: their own database and bucket, the migrations, and emptying the
library between tests."""
import os

# Tests never touch the application's own data. These two lines must stay above every
# other import: the settings are read once, the first time any code asks for them.
os.environ["POSTGRES_DB"] = "moments_test"
os.environ["S3_BUCKET"] = "moments-test"

from collections.abc import Iterator  # noqa: E402

import pytest  # noqa: E402
import sqlalchemy  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.db import get_engine  # noqa: E402
from app.storage import ensure_bucket, get_s3_client  # noqa: E402

TEST_DATABASE = "moments_test"
TEST_BUCKET = "moments-test"


def require_test_targets() -> None:
    """Stop at once if the tests are pointed at anything but their own database and bucket."""
    settings = get_settings()
    if settings.postgres_db != TEST_DATABASE or settings.s3_bucket != TEST_BUCKET:
        raise RuntimeError(
            f"tests must use database {TEST_DATABASE} and bucket {TEST_BUCKET}, "
            f"not {settings.postgres_db} and {settings.s3_bucket}"
        )


@pytest.fixture(scope="session", autouse=True)
def test_database() -> None:
    """Create the tests' database if it does not exist, once per test run.

    It connects to the maintenance database postgres in autocommit mode, because CREATE DATABASE cannot
    run inside a transaction.
    """
    require_test_targets()
    admin = sqlalchemy.create_engine(get_settings().database_url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        found = connection.execute(
            sqlalchemy.text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": TEST_DATABASE}
        ).scalar()
        if not found:
            connection.execute(sqlalchemy.text(f'CREATE DATABASE "{TEST_DATABASE}"'))
    admin.dispose()


@pytest.fixture(scope="session", autouse=True)
def apply_migrations(test_database: None) -> None:
    """Bring the tests' database to the newest migration, once per test run."""
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture(scope="session", autouse=True)
def prepare_storage(test_database: None) -> None:
    """Create the tests' bucket if it does not exist, once per test run."""
    ensure_bucket()


def _empty_library() -> None:
    """Delete every job, every moment, every transcript segment, every clip, every video, every stored
    object and every unfinished upload in the tests' database and bucket.

    It first makes sure the settings point at the tests' database and bucket and raises RuntimeError
    otherwise, so it can never delete the application's data.
    """
    require_test_targets()
    with get_engine().begin() as connection:
        connection.execute(sqlalchemy.text("DELETE FROM jobs"))
        # Moments and transcript segments point at videos and moments at clips, so they go before both.
        connection.execute(sqlalchemy.text("DELETE FROM moments"))
        connection.execute(sqlalchemy.text("DELETE FROM transcript_segments"))
        # Clips point at videos, so they have to go first.
        connection.execute(sqlalchemy.text("DELETE FROM clips"))
        connection.execute(sqlalchemy.text("DELETE FROM videos"))
    client = get_s3_client()
    bucket = get_settings().s3_bucket
    for page in client.get_paginator("list_objects_v2").paginate(Bucket=bucket):
        for item in page.get("Contents", []):
            client.delete_object(Bucket=bucket, Key=item["Key"])
    for upload in client.list_multipart_uploads(Bucket=bucket).get("Uploads", []):
        client.abort_multipart_upload(Bucket=bucket, Key=upload["Key"], UploadId=upload["UploadId"])


@pytest.fixture
def clean_library() -> Iterator[None]:
    """Start and end a test with no videos, no jobs and an empty bucket."""
    _empty_library()
    yield
    _empty_library()
