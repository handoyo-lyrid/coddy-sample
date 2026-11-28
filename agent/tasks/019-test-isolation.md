# 019: Tests use their own database and bucket

## Goal
The backend tests stop sharing data with the running application. They run in their own database, `moments_test`, and their own bucket, `moments-test`, and the cleanup code refuses to run anywhere else. Until now a test run deleted every video, job and stored file of the application itself; with real uploads that would destroy a person's library.

## Context
- Nothing is installed on the host. Python runs only in containers. Do not run `pip`, `python` or `node` on the host.
- The backend reads its configuration from environment variables once, the first time `get_settings()` is called (`backend/app/config.py`; the result is cached). `POSTGRES_DB` is the database name and `S3_BUCKET` the bucket name. The test setup sets both variables before anything has asked for the settings, so every part of the app under test uses the test database and the test bucket.
- The database user of this project may create databases. The setup connects to the maintenance database `postgres` and creates `moments_test` if it does not exist; the migrations then run in it as before.
- Only test files change in this task. No file under `backend/app/` changes.
- Both files below are given complete. Do not change them.

## Files
Use LF line endings and no byte-order mark in every file. Create and edit files with your file tool. If your file tool fails, you may write a file through the shell, but then check that it has LF line endings, no byte-order mark and only ASCII characters. Do not use git to restore or change files.

### Replace `backend/tests/conftest.py`
The whole file must be exactly:

```python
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
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture(scope="session", autouse=True)
def prepare_storage(test_database: None) -> None:
    ensure_bucket()


def _empty_library() -> None:
    require_test_targets()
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
```

The `# noqa: E402` comments are intended: the imports must come after the two `os.environ` lines.

### Create `backend/tests/test_isolation.py`
Exactly:

```python
import pytest
import sqlalchemy

from app.config import get_settings
from app.db import get_engine
from app.storage import get_s3_client
from tests import conftest


def test_tests_use_their_own_database() -> None:
    assert get_settings().postgres_db == "moments_test"
    with get_engine().connect() as connection:
        assert connection.execute(sqlalchemy.text("SELECT current_database()")).scalar_one() == "moments_test"


def test_tests_use_their_own_bucket() -> None:
    assert get_settings().s3_bucket == "moments-test"
    get_s3_client().head_bucket(Bucket="moments-test")


def test_cleanup_refuses_to_touch_the_application_data(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "s3_bucket", "moments")
    with pytest.raises(RuntimeError, match="tests must use"):
        conftest._empty_library()
    monkeypatch.setattr(get_settings(), "s3_bucket", "moments-test")
    monkeypatch.setattr(get_settings(), "postgres_db", "moments")
    with pytest.raises(RuntimeError, match="tests must use"):
        conftest.require_test_targets()
```

## Constraints
- Python 3.13. No new dependency; do not change `backend/requirements.in` or `backend/requirements.txt`.
- Do not change any file under `backend/app/`, any other test file, `compose.yaml` or `.env.example`.
- Do not create or change any file other than the two named above and your report. In particular do not change `frontend/`, `README.md`, `AGENTS.md`, `.vscode/tasks.json` or anything under `agent/` except your report.

## Settings
- runMinutes: 9
- reason: the dispatch skill requires the coder to run in the foreground, and the supervisor's tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order. Other containers of this project may already be running; leave them as they are and do not run `docker compose down`.

- `docker compose build backend`: exit code 0.
- `docker compose run --rm backend pytest -q`: exit code 0, and the last line of output starts with `114 passed`. (Before this task it reports 111 passed.) The run takes about two minutes; wait for it and do not start it twice.
- `docker compose exec -T db psql -U moments -d postgres -Atc "select count(*) from pg_database where datname = 'moments_test'"`: prints `1`. The test database now exists.
- `docker compose exec -T db psql -U moments -d moments_test -Atc "select count(*) from videos"`: prints `0`. The tests clean up after themselves in their own database.
