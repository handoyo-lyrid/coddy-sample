# 011: Data model for videos, and database sessions

## Goal
The database gets a `videos` table, the backend gets SQLAlchemy models for `videos` and `jobs`, and code can open database sessions. A test compares the models with the migrated database, so the two cannot drift apart. Later tasks (upload, library, processing) build on these.

## Context
- Nothing is installed on the host. Python runs only in containers. Do not run `pip`, `python`, `alembic` or `node` on the host.
- Migrations are hand-written Alembic files in `backend/migrations/versions/`. `0001_create_jobs.py` is the existing one; imitate its style. The backend applies migrations when it starts and the tests apply them before they run (`backend/tests/conftest.py`).
- The models in `backend/app/models.py` are given complete below. They are the definition of the tables. Your migration must create the `videos` table so that it matches the `Video` model exactly; the test `test_models_match_the_migrated_database` fails if it does not.
- `backend/app/db.py` already has `get_engine()` and `check_database()`. You add two functions to it and change nothing that exists.
- One existing test hard-codes the newest migration as `"0001"`. That stops being true with this task, so that one assertion changes as described below. This is the only change allowed in an existing test.

## Files
Use LF line endings and no byte-order mark in every file. Create and edit files with your file tool, not with shell commands. Use only ASCII characters.

### Create `backend/app/models.py`
Exactly:

```python
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, Boolean, CheckConstraint, DateTime, Double, Identity, Index, Integer, Text, Uuid, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (
        CheckConstraint("status IN ('queued', 'running', 'succeeded', 'failed')", name="ck_jobs_status"),
        Index("ix_jobs_status_run_after", "status", "run_after"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    kind: Mapped[str] = mapped_column(Text)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    status: Mapped[str] = mapped_column(Text, server_default="queued")
    attempts: Mapped[int] = mapped_column(Integer, server_default="0")
    max_attempts: Mapped[int] = mapped_column(Integer, server_default="3")
    run_after: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    locked_by: Mapped[str | None] = mapped_column(Text)
    last_error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Video(Base):
    __tablename__ = "videos"
    __table_args__ = (
        CheckConstraint("status IN ('uploading', 'processing', 'ready', 'failed')", name="ck_videos_status"),
        Index("ix_videos_created_at", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    filename: Mapped[str] = mapped_column(Text)
    content_type: Mapped[str | None] = mapped_column(Text)
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    status: Mapped[str] = mapped_column(Text, server_default="uploading")
    original_key: Mapped[str] = mapped_column(Text)
    upload_id: Mapped[str | None] = mapped_column(Text)
    part_size: Mapped[int] = mapped_column(BigInteger)
    duration_seconds: Mapped[float | None] = mapped_column(Double)
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    rotation: Mapped[int | None] = mapped_column(Integer)
    video_codec: Mapped[str | None] = mapped_column(Text)
    has_audio: Mapped[bool | None] = mapped_column(Boolean)
    is_hdr: Mapped[bool | None] = mapped_column(Boolean)
    recorded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    thumbnail_key: Mapped[str | None] = mapped_column(Text)
    preview_key: Mapped[str | None] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
```

### Create `backend/migrations/versions/0002_create_videos.py`
Module docstring: `create videos table`. Module-level names: `revision = "0002"`, `down_revision = "0001"`, `branch_labels = None`, `depends_on = None`.

`upgrade()` creates the table `videos` with `op.create_table`, with these columns in this order:

| Column | Type | Null | Server default |
|---|---|---|---|
| `id` | `sa.Uuid()`, primary key | no | none |
| `filename` | `sa.Text()` | no | none |
| `content_type` | `sa.Text()` | yes | none |
| `size_bytes` | `sa.BigInteger()` | no | none |
| `status` | `sa.Text()` | no | `"uploading"` |
| `original_key` | `sa.Text()` | no | none |
| `upload_id` | `sa.Text()` | yes | none |
| `part_size` | `sa.BigInteger()` | no | none |
| `duration_seconds` | `sa.Double()` | yes | none |
| `width` | `sa.Integer()` | yes | none |
| `height` | `sa.Integer()` | yes | none |
| `rotation` | `sa.Integer()` | yes | none |
| `video_codec` | `sa.Text()` | yes | none |
| `has_audio` | `sa.Boolean()` | yes | none |
| `is_hdr` | `sa.Boolean()` | yes | none |
| `recorded_at` | `sa.DateTime(timezone=True)` | yes | none |
| `thumbnail_key` | `sa.Text()` | yes | none |
| `preview_key` | `sa.Text()` | yes | none |
| `error` | `sa.Text()` | yes | none |
| `created_at` | `sa.DateTime(timezone=True)` | no | `sa.func.now()` |
| `updated_at` | `sa.DateTime(timezone=True)` | no | `sa.func.now()` |

Pass defaults as `server_default=...`. The `id` column has no default in the database: the application makes the id.

In the same `op.create_table` call add `sa.CheckConstraint("status IN ('uploading', 'processing', 'ready', 'failed')", name="ck_videos_status")`.

After the table: `op.create_index("ix_videos_created_at", "videos", ["created_at"])`.

`downgrade()` drops the index (`op.drop_index("ix_videos_created_at", table_name="videos")`) and then the table.

### Change `backend/app/db.py`
Keep everything that is there. Add at the end:

- `get_session_factory() -> sessionmaker[Session]`, decorated with `functools.lru_cache`, returning `sessionmaker(bind=get_engine(), expire_on_commit=False)`.
- `get_session() -> Iterator[Session]`: a generator for use as a FastAPI dependency. It creates a session with `get_session_factory()()`, yields it, and closes it in a `finally` block. It does not commit; the caller commits.

Add the imports these need (`Iterator` from `collections.abc`; `Session` and `sessionmaker` from `sqlalchemy.orm`).

### Change `backend/tests/test_migrations.py`
In `test_database_is_at_head` only, replace the line

```python
    assert value == "0001"
```

with

```python
    assert value == ScriptDirectory.from_config(Config("alembic.ini")).get_current_head()
```

and add the two imports this needs at the top of the file: `from alembic.config import Config` and `from alembic.script import ScriptDirectory`. Change nothing else in this file.

### Create `backend/tests/test_models.py`
Exactly:

```python
import uuid

import pytest
import sqlalchemy
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy.exc import IntegrityError

from app.db import get_engine, get_session, get_session_factory
from app.models import Base, Job, Video


def make_video(**overrides: object) -> Video:
    values: dict[str, object] = {
        "filename": "holiday.mov",
        "size_bytes": 1234,
        "original_key": f"originals/{uuid.uuid4()}/original.mov",
        "part_size": 16 * 1024 * 1024,
    }
    values.update(overrides)
    return Video(**values)


def test_models_match_the_migrated_database() -> None:
    with get_engine().connect() as connection:
        differences = compare_metadata(MigrationContext.configure(connection), Base.metadata)
    assert differences == []


def test_video_gets_an_id_and_defaults() -> None:
    with get_session_factory()() as session:
        video = make_video()
        session.add(video)
        session.flush()
        session.refresh(video)
        assert isinstance(video.id, uuid.UUID)
        assert video.status == "uploading"
        assert video.created_at is not None
        assert video.updated_at is not None
        assert video.duration_seconds is None
        assert video.thumbnail_key is None
        session.rollback()


def test_video_status_must_be_known() -> None:
    with get_session_factory()() as session:
        session.add(make_video(status="bogus"))
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()


def test_video_round_trip_keeps_metadata() -> None:
    with get_session_factory()() as session:
        video = make_video(duration_seconds=12.5, width=1080, height=1920, rotation=90, has_audio=True, is_hdr=False)
        session.add(video)
        session.flush()
        session.expire_all()
        loaded = session.get(Video, video.id)
        assert loaded is not None
        assert (loaded.duration_seconds, loaded.width, loaded.height, loaded.rotation) == (12.5, 1080, 1920, 90)
        assert (loaded.has_audio, loaded.is_hdr) == (True, False)
        session.rollback()


def test_job_model_uses_the_jobs_table_defaults() -> None:
    with get_session_factory()() as session:
        job = Job(kind="example")
        session.add(job)
        session.flush()
        session.refresh(job)
        assert (job.status, job.attempts, job.max_attempts, job.payload) == ("queued", 0, 3, {})
        session.rollback()


def test_get_session_yields_a_working_session_and_closes_it() -> None:
    generator = get_session()
    session = next(generator)
    assert session.execute(sqlalchemy.text("SELECT 1")).scalar_one() == 1
    with pytest.raises(StopIteration):
        next(generator)


def test_no_test_left_rows_behind() -> None:
    with get_engine().connect() as connection:
        assert connection.execute(sqlalchemy.text("SELECT count(*) FROM videos")).scalar_one() == 0
```

## Constraints
- Python 3.13. No new dependency; do not change `backend/requirements.in` or `backend/requirements.txt`.
- Type hints on every function you write. No comments that restate the code.
- Do not change `backend/migrations/versions/0001_create_jobs.py` or `backend/migrations/env.py`.
- Do not change `backend/app/models.py` or `backend/tests/test_models.py` after creating them with the content above. If the comparison test fails, the migration is what must change. If you believe a test is wrong, say so in your report and stop.
- Do not create or change any file other than the five named above and your report. In particular do not change other tests, `backend/Dockerfile`, `compose.yaml`, `frontend/`, `README.md`, `AGENTS.md`, `.vscode/tasks.json` or anything under `agent/` except your report.

## Settings
- runMinutes: 9
- reason: the dispatch skill requires the coder to run in the foreground, and the supervisor's tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order. Other containers of this project may already be running; leave them as they are and do not run `docker compose down`.

- `docker compose build backend`: exit code 0.
- `docker compose run --rm backend pytest -q`: exit code 0, and the last line of output starts with `32 passed`. (Before this task it reports 25 passed.)
- `docker compose run --rm backend alembic downgrade 0001`: exit code 0. This proves the downgrade works.
- `docker compose run --rm backend alembic upgrade head`: exit code 0.
- `docker compose run --rm backend alembic current`: the output contains `0002 (head)`.
