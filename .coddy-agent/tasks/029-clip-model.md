# 029: The clips table and its model

## Goal
The database gets a table `clips`, and the backend a model `Clip` for it. A clip is a piece of a video that a person marked: where it starts, where it ends, what it is called, and later the file that was exported for it. This task adds the table, the model and their tests. Nothing uses them yet; the API and the export come in later tasks.

## Context
- The models live in `backend/app/models.py` and every table is created by a hand-written Alembic migration in `backend/migrations/versions/`. An existing test compares the models with the migrated database and fails when they disagree, so the model and the migration below must be copied exactly.
- A clip points at its video with a foreign key. The database therefore refuses to delete a video that has clips. That is wanted: originals are never deleted.
- The cleanup that runs between tests deletes all videos. With the new table it has to delete the clips first, or the database refuses. That is the one change to `backend/tests/conftest.py`.
- The schema is decided. Do not add, rename or leave out a column, a constraint or an index.

## Files

### Change `backend/app/models.py`
Two changes.

1. In the long `from sqlalchemy import ...` line, add `ForeignKey` between `Double` and `Identity`. The line becomes:

```python
from sqlalchemy import BigInteger, Boolean, CheckConstraint, DateTime, Double, ForeignKey, Identity, Index, Integer, Text, Uuid, func, text
```

2. Add this class at the end of the file, after the class `Video`, with two empty lines before it:

```python
class Clip(Base):
    """One clip that a person cut from a video (table `clips`).

    `video_id` is the video it is cut from; the original file is only read. `name` is what the person
    called the moment. `start_seconds` and `end_seconds` are positions in the video. `status` goes from
    `processing` to `ready` or `failed`. `export_key` is the object key of the exported file, and
    `duration_seconds`, `width`, `height` and `size_bytes` are read from that file; all five are null
    until the clip is ready. `error` says why the export failed.
    """

    __tablename__ = "clips"
    __table_args__ = (
        CheckConstraint("status IN ('processing', 'ready', 'failed')", name="ck_clips_status"),
        CheckConstraint("start_seconds >= 0 AND end_seconds > start_seconds", name="ck_clips_range"),
        Index("ix_clips_video_id_created_at", "video_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    video_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("videos.id", name="fk_clips_video_id_videos"))
    name: Mapped[str] = mapped_column(Text)
    start_seconds: Mapped[float] = mapped_column(Double)
    end_seconds: Mapped[float] = mapped_column(Double)
    status: Mapped[str] = mapped_column(Text, server_default="processing")
    export_key: Mapped[str | None] = mapped_column(Text)
    duration_seconds: Mapped[float | None] = mapped_column(Double)
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    size_bytes: Mapped[int | None] = mapped_column(BigInteger)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
```

Do not change the classes that are already there.

### Create `backend/migrations/versions/0003_create_clips.py`
Exactly this content:

```python
"""create clips table"""
import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create the clips table: one row per clip a person cut from a video."""
    op.create_table(
        "clips",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("video_id", sa.Uuid(), sa.ForeignKey("videos.id", name="fk_clips_video_id_videos"), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("start_seconds", sa.Double(), nullable=False),
        sa.Column("end_seconds", sa.Double(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False, server_default="processing"),
        sa.Column("export_key", sa.Text(), nullable=True),
        sa.Column("duration_seconds", sa.Double(), nullable=True),
        sa.Column("width", sa.Integer(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
        sa.Column("size_bytes", sa.BigInteger(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("status IN ('processing', 'ready', 'failed')", name="ck_clips_status"),
        sa.CheckConstraint("start_seconds >= 0 AND end_seconds > start_seconds", name="ck_clips_range"),
    )
    op.create_index("ix_clips_video_id_created_at", "clips", ["video_id", "created_at"])


def downgrade() -> None:
    """Drop the clips table and its index."""
    op.drop_index("ix_clips_video_id_created_at", table_name="clips")
    op.drop_table("clips")
```

### Change `backend/tests/conftest.py`
In the function `_empty_library`, two changes and nothing else:

1. Between the line that deletes from `jobs` and the line that deletes from `videos`, add these two lines (indented like the lines around them, eight spaces):

```python
        # Clips point at videos, so they have to go first.
        connection.execute(sqlalchemy.text("DELETE FROM clips"))
```

2. Its docstring starts with `Delete every job, every video, every stored object`. Change that to `Delete every job, every clip, every video, every stored object`.

The two lines at the top of the file that set environment variables stay where they are, above every import.

### Create `backend/tests/test_clip_model.py`
Exactly this content:

```python
import uuid

import pytest
import sqlalchemy
from sqlalchemy.exc import IntegrityError

from app.db import get_engine, get_session_factory
from app.models import Clip, Video


def make_video() -> Video:
    """A video row with the fields that have no default filled in."""
    return Video(
        filename="holiday.mov",
        size_bytes=1234,
        original_key=f"originals/{uuid.uuid4()}/original.mov",
        part_size=16 * 1024 * 1024,
    )


def make_clip(video: Video, **overrides: object) -> Clip:
    """A clip of seconds 10 to 20 of the video, with the given fields changed."""
    values: dict[str, object] = {"video_id": video.id, "name": "First steps", "start_seconds": 10.0, "end_seconds": 20.0}
    values.update(overrides)
    return Clip(**values)


def test_clips_table_has_expected_columns() -> None:
    columns = sqlalchemy.inspect(get_engine()).get_columns("clips")
    assert [column["name"] for column in columns] == [
        "id",
        "video_id",
        "name",
        "start_seconds",
        "end_seconds",
        "status",
        "export_key",
        "duration_seconds",
        "width",
        "height",
        "size_bytes",
        "error",
        "created_at",
        "updated_at",
    ]


def test_clips_index_exists() -> None:
    indexes = sqlalchemy.inspect(get_engine()).get_indexes("clips")
    index = next((i for i in indexes if i["name"] == "ix_clips_video_id_created_at"), None)
    assert index is not None
    assert index["column_names"] == ["video_id", "created_at"]


def test_clip_gets_an_id_and_defaults() -> None:
    with get_session_factory()() as session:
        video = make_video()
        session.add(video)
        session.flush()
        clip = make_clip(video)
        session.add(clip)
        session.flush()
        session.refresh(clip)
        assert isinstance(clip.id, uuid.UUID)
        assert clip.status == "processing"
        assert (clip.name, clip.start_seconds, clip.end_seconds) == ("First steps", 10.0, 20.0)
        assert (clip.export_key, clip.duration_seconds, clip.width, clip.height, clip.size_bytes, clip.error) == (None,) * 6
        assert clip.created_at is not None
        assert clip.updated_at is not None
        session.rollback()


@pytest.mark.parametrize(
    "overrides",
    [
        {"status": "bogus"},
        {"start_seconds": -0.5},
        {"start_seconds": 20.0, "end_seconds": 20.0},
        {"start_seconds": 20.0, "end_seconds": 10.0},
    ],
)
def test_the_database_refuses_a_clip_that_makes_no_sense(overrides: dict[str, object]) -> None:
    with get_session_factory()() as session:
        video = make_video()
        session.add(video)
        session.flush()
        session.add(make_clip(video, **overrides))
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()


def test_a_clip_needs_an_existing_video() -> None:
    with get_session_factory()() as session:
        session.add(Clip(video_id=uuid.uuid4(), name="Orphan", start_seconds=0.0, end_seconds=1.0))
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()


def test_a_video_that_has_clips_cannot_be_deleted() -> None:
    with get_session_factory()() as session:
        video = make_video()
        session.add(video)
        session.flush()
        session.add(make_clip(video))
        session.flush()
        with pytest.raises(IntegrityError):
            session.execute(sqlalchemy.delete(Video).where(Video.id == video.id))
        session.rollback()


def test_the_cleanup_between_tests_copes_with_clips(clean_library: None) -> None:
    # The rows are committed on purpose: the fixture's cleanup must be able to remove them.
    with get_session_factory()() as session:
        video = make_video()
        session.add(video)
        session.flush()
        session.add(make_clip(video))
        session.commit()


def test_no_test_left_clips_behind() -> None:
    with get_engine().connect() as connection:
        assert connection.execute(sqlalchemy.text("SELECT count(*) FROM clips")).scalar_one() == 0
```

## Constraints
- Python 3.13, SQLAlchemy 2.1, Alembic 1.20. No new dependencies.
- Do not create or change any file other than the four named above and your report. In particular do not change the existing migrations, `backend/tests/test_models.py` or `backend/tests/test_migrations.py`.
- The files this spec gives complete contain a few lines longer than 110 characters. Keep them as given.

## Settings
- runMinutes: 9
- reason: this machine has no dispatcher, so the supervisor starts the coder in the foreground, and its tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order.

- `docker compose build backend`: exit code 0.
- `docker compose run --rm backend pytest -q tests/test_clip_model.py tests/test_models.py tests/test_migrations.py`: exit code 0, and the last line of the output contains `23 passed`. (Before this task `tests/test_clip_model.py` does not exist.)
- `docker compose run --rm backend pytest -q`: exit code 0, and the last line of the output contains `141 passed`. (Before this task it reports `130 passed`.)
