from collections.abc import Iterator

import pytest
import sqlalchemy
from alembic import command
from alembic.config import Config

from app.config import get_settings
from app.db import get_engine
from app.storage import ensure_bucket, get_s3_client


@pytest.fixture(scope="session", autouse=True)
def apply_migrations() -> None:
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture(scope="session", autouse=True)
def prepare_storage() -> None:
    ensure_bucket()


def _empty_library() -> None:
    with get_engine().begin() as connection:
        connection.execute(sqlalchemy.text("DELETE FROM jobs"))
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
