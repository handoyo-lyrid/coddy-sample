# 040: Tables for analysis state, moments and transcript segments

## Goal
The database gets what the analysis of a video will write: three new columns on `videos` (the state of the analysis, its error, the language of the speech), a table `moments` (the candidate moments the analysis proposes and what a person decided about each), and a table `transcript_segments` (the transcribed speech, searchable). This task adds the migration, the models and their tests. Nothing uses them yet; the analysis and the API come in later tasks.

## Context
- The models live in `backend/app/models.py` and every table is created by a hand-written Alembic migration in `backend/migrations/versions/`. The existing test `test_models_match_the_migrated_database` in `backend/tests/test_models.py` compares the models with the migrated database and fails when they disagree, so the model file and the migration below must be copied exactly.
- `search_vector` is a column the database computes itself from `content` (a stored generated column). The code never writes it; search reads it.
- The cleanup that runs between tests deletes all clips and videos. Moments point at videos and at clips, and transcript segments at videos, so the cleanup has to delete them first, or the database refuses. That is the one change to `backend/tests/conftest.py`.
- The schema is decided. Do not add, rename or leave out a column, a constraint or an index.

## Files

### Replace `backend/app/models.py`
The whole file must be exactly this content. Compared with the file now, it adds `Computed` and `TSVECTOR` to the imports, three columns, a check constraint and a paragraph of docstring to `Video`, and the two classes `Moment` and `TranscriptSegment` at the end. Nothing else changes.

```python
"""The database tables as SQLAlchemy models.

A change here needs a migration in `backend/migrations/versions/`.
"""
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, Boolean, CheckConstraint, Computed, DateTime, Double, ForeignKey, Identity, Index, Integer, Text, Uuid, func, text
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """The base class that all models share."""
    pass


class Job(Base):
    """One background job (table `jobs`).

    `kind` names the handler that runs it and `payload` is the handler's JSON argument. `status` is
    `queued`, `running`, `succeeded` or `failed`. `attempts` counts how often it was started and
    `max_attempts` limits that. `run_after` is the earliest time it may run, which is how a retry is
    delayed. `locked_at` and `locked_by` say when and by which worker it was taken. `last_error` is
    the text of the last failure.
    """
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
    """One uploaded video (table `videos`).

    `status` goes from `uploading` to `processing` and then to `ready` or `failed`. `original_key` is
    the object key of the original file, which is never changed or deleted. `upload_id` is the
    storage's multipart upload id while the upload runs and null afterwards; `part_size` is the size
    of the upload's parts, fixed when the upload starts. `duration_seconds`, `width`, `height`,
    `rotation`, `video_codec`, `has_audio`, `is_hdr` and `recorded_at` are read from the file during
    processing and are null before; `width` and `height` are the picture as it is shown, with the
    rotation already applied. `thumbnail_key` and `preview_key` are the object keys of the generated
    files, null until the video is ready. `error` says why processing failed.

    `analysis_status` is null for a video that was never analysed, then `queued`, then `done` or
    `failed`; `analysis_error` says why the analysis failed. `transcript_language` is the language the
    speech recogniser detected, null when the video has no speech or was not analysed.
    """
    __tablename__ = "videos"
    __table_args__ = (
        CheckConstraint("status IN ('uploading', 'processing', 'ready', 'failed')", name="ck_videos_status"),
        CheckConstraint("analysis_status IN ('queued', 'done', 'failed')", name="ck_videos_analysis_status"),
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
    analysis_status: Mapped[str | None] = mapped_column(Text)
    analysis_error: Mapped[str | None] = mapped_column(Text)
    transcript_language: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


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


class Moment(Base):
    """One candidate moment that the analysis proposed in a video (table `moments`).

    `rank` orders the candidates of one video, 1 being the best, and `score` is between 0 and 1.
    `reason` is the plain-language explanation shown to a person, and `signals` the list of events it
    was built from (each with `kind`, `start_seconds`, `end_seconds`, `strength` and `detail`).
    `suggested_start_seconds` and `suggested_end_seconds` are what the analysis proposed and never
    change; `start_seconds` and `end_seconds` start equal to them and hold the person's adjustment.
    `status` is `suggested` until a person accepts or dismisses it. `clip_id` is the clip made when it
    was accepted.
    """

    __tablename__ = "moments"
    __table_args__ = (
        CheckConstraint("status IN ('suggested', 'accepted', 'dismissed')", name="ck_moments_status"),
        CheckConstraint("start_seconds >= 0 AND end_seconds > start_seconds", name="ck_moments_range"),
        CheckConstraint(
            "suggested_start_seconds >= 0 AND suggested_end_seconds > suggested_start_seconds",
            name="ck_moments_suggested_range",
        ),
        Index("ix_moments_video_id_rank", "video_id", "rank"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    video_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("videos.id", name="fk_moments_video_id_videos"))
    rank: Mapped[int] = mapped_column(Integer)
    score: Mapped[float] = mapped_column(Double)
    reason: Mapped[str] = mapped_column(Text)
    signals: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    suggested_start_seconds: Mapped[float] = mapped_column(Double)
    suggested_end_seconds: Mapped[float] = mapped_column(Double)
    start_seconds: Mapped[float] = mapped_column(Double)
    end_seconds: Mapped[float] = mapped_column(Double)
    status: Mapped[str] = mapped_column(Text, server_default="suggested")
    clip_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("clips.id", name="fk_moments_clip_id_clips"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class TranscriptSegment(Base):
    """One piece of transcribed speech in a video (table `transcript_segments`).

    `start_seconds` and `end_seconds` are positions in the video and `content` is the words said.
    `search_vector` is computed by the database from `content` and is what search looks in; the
    `simple` configuration splits words without stemming, so it works the same for every language.
    """

    __tablename__ = "transcript_segments"
    __table_args__ = (
        Index("ix_transcript_segments_video_id_start_seconds", "video_id", "start_seconds"),
        Index("ix_transcript_segments_search_vector", "search_vector", postgresql_using="gin"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    video_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("videos.id", name="fk_transcript_segments_video_id_videos")
    )
    start_seconds: Mapped[float] = mapped_column(Double)
    end_seconds: Mapped[float] = mapped_column(Double)
    content: Mapped[str] = mapped_column(Text)
    search_vector: Mapped[Any] = mapped_column(TSVECTOR, Computed("to_tsvector('simple', content)", persisted=True))
```

### Create `backend/migrations/versions/0004_create_moments.py`
Exactly this content:

```python
"""add analysis state to videos, create moments and transcript_segments tables"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add the analysis columns to videos and create the moments and transcript_segments tables."""
    op.add_column("videos", sa.Column("analysis_status", sa.Text(), nullable=True))
    op.add_column("videos", sa.Column("analysis_error", sa.Text(), nullable=True))
    op.add_column("videos", sa.Column("transcript_language", sa.Text(), nullable=True))
    op.create_check_constraint(
        "ck_videos_analysis_status", "videos", "analysis_status IN ('queued', 'done', 'failed')"
    )
    op.create_table(
        "moments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("video_id", sa.Uuid(), sa.ForeignKey("videos.id", name="fk_moments_video_id_videos"), nullable=False),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("score", sa.Double(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("signals", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("suggested_start_seconds", sa.Double(), nullable=False),
        sa.Column("suggested_end_seconds", sa.Double(), nullable=False),
        sa.Column("start_seconds", sa.Double(), nullable=False),
        sa.Column("end_seconds", sa.Double(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False, server_default="suggested"),
        sa.Column("clip_id", sa.Uuid(), sa.ForeignKey("clips.id", name="fk_moments_clip_id_clips"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("status IN ('suggested', 'accepted', 'dismissed')", name="ck_moments_status"),
        sa.CheckConstraint("start_seconds >= 0 AND end_seconds > start_seconds", name="ck_moments_range"),
        sa.CheckConstraint(
            "suggested_start_seconds >= 0 AND suggested_end_seconds > suggested_start_seconds",
            name="ck_moments_suggested_range",
        ),
    )
    op.create_index("ix_moments_video_id_rank", "moments", ["video_id", "rank"])
    op.create_table(
        "transcript_segments",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), primary_key=True),
        sa.Column(
            "video_id",
            sa.Uuid(),
            sa.ForeignKey("videos.id", name="fk_transcript_segments_video_id_videos"),
            nullable=False,
        ),
        sa.Column("start_seconds", sa.Double(), nullable=False),
        sa.Column("end_seconds", sa.Double(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column(
            "search_vector",
            postgresql.TSVECTOR(),
            sa.Computed("to_tsvector('simple', content)", persisted=True),
            nullable=True,
        ),
    )
    op.create_index(
        "ix_transcript_segments_video_id_start_seconds", "transcript_segments", ["video_id", "start_seconds"]
    )
    op.create_index(
        "ix_transcript_segments_search_vector", "transcript_segments", ["search_vector"], postgresql_using="gin"
    )


def downgrade() -> None:
    """Drop the two tables and their indexes, then the analysis columns of videos."""
    op.drop_index("ix_transcript_segments_search_vector", table_name="transcript_segments")
    op.drop_index("ix_transcript_segments_video_id_start_seconds", table_name="transcript_segments")
    op.drop_table("transcript_segments")
    op.drop_index("ix_moments_video_id_rank", table_name="moments")
    op.drop_table("moments")
    op.drop_constraint("ck_videos_analysis_status", "videos", type_="check")
    op.drop_column("videos", "transcript_language")
    op.drop_column("videos", "analysis_error")
    op.drop_column("videos", "analysis_status")
```

### Change `backend/tests/conftest.py`
Replace the whole function `_empty_library` (from the line `def _empty_library() -> None:` down to and including its last line, the one that calls `abort_multipart_upload`) with exactly this:

```python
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
```

Nothing else in the file changes. The two lines at the top that set environment variables stay where they are, above every import.

### Create `backend/tests/test_moment_model.py`
Exactly this content:

```python
import uuid

import pytest
import sqlalchemy
from sqlalchemy.exc import IntegrityError

from app.db import get_engine, get_session_factory
from app.models import Clip, Moment, TranscriptSegment, Video


def make_video(**overrides: object) -> Video:
    """A video row with the fields that have no default filled in, and the given fields changed."""
    values: dict[str, object] = {
        "filename": "holiday.mov",
        "size_bytes": 1234,
        "original_key": f"originals/{uuid.uuid4()}/original.mov",
        "part_size": 16 * 1024 * 1024,
    }
    values.update(overrides)
    return Video(**values)


def make_moment(video: Video, **overrides: object) -> Moment:
    """A moment of seconds 12 to 17 of the video, ranked first, with the given fields changed."""
    values: dict[str, object] = {
        "video_id": video.id,
        "rank": 1,
        "score": 0.85,
        "reason": "Loud: 30 dB louder than the rest of the video.",
        "suggested_start_seconds": 12.0,
        "suggested_end_seconds": 17.0,
        "start_seconds": 12.0,
        "end_seconds": 17.0,
    }
    values.update(overrides)
    return Moment(**values)


def test_videos_have_the_analysis_columns() -> None:
    columns = [column["name"] for column in sqlalchemy.inspect(get_engine()).get_columns("videos")]
    assert columns[-3:] == ["analysis_status", "analysis_error", "transcript_language"]


def test_moments_table_has_expected_columns() -> None:
    columns = sqlalchemy.inspect(get_engine()).get_columns("moments")
    assert [column["name"] for column in columns] == [
        "id",
        "video_id",
        "rank",
        "score",
        "reason",
        "signals",
        "suggested_start_seconds",
        "suggested_end_seconds",
        "start_seconds",
        "end_seconds",
        "status",
        "clip_id",
        "created_at",
        "updated_at",
    ]


def test_transcript_segments_table_has_expected_columns() -> None:
    columns = sqlalchemy.inspect(get_engine()).get_columns("transcript_segments")
    assert [column["name"] for column in columns] == [
        "id",
        "video_id",
        "start_seconds",
        "end_seconds",
        "content",
        "search_vector",
    ]


@pytest.mark.parametrize(
    ("table", "name", "columns"),
    [
        ("moments", "ix_moments_video_id_rank", ["video_id", "rank"]),
        ("transcript_segments", "ix_transcript_segments_video_id_start_seconds", ["video_id", "start_seconds"]),
        ("transcript_segments", "ix_transcript_segments_search_vector", ["search_vector"]),
    ],
)
def test_the_indexes_exist(table: str, name: str, columns: list[str]) -> None:
    indexes = sqlalchemy.inspect(get_engine()).get_indexes(table)
    index = next((i for i in indexes if i["name"] == name), None)
    assert index is not None
    assert index["column_names"] == columns


def test_a_new_video_has_no_analysis() -> None:
    with get_session_factory()() as session:
        video = make_video()
        session.add(video)
        session.flush()
        session.refresh(video)
        assert (video.analysis_status, video.analysis_error, video.transcript_language) == (None, None, None)
        session.rollback()


def test_the_analysis_status_must_be_known() -> None:
    with get_session_factory()() as session:
        session.add(make_video(analysis_status="running"))
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()


def test_moment_gets_an_id_and_defaults() -> None:
    with get_session_factory()() as session:
        video = make_video()
        session.add(video)
        session.flush()
        moment = make_moment(video)
        session.add(moment)
        session.flush()
        session.refresh(moment)
        assert isinstance(moment.id, uuid.UUID)
        assert moment.status == "suggested"
        assert moment.signals == []
        assert moment.clip_id is None
        assert moment.created_at is not None
        assert moment.updated_at is not None
        session.rollback()


def test_moment_keeps_its_signals() -> None:
    signals = [{"kind": "loud", "start_seconds": 12.0, "end_seconds": 16.0, "strength": 1.0, "detail": "30 dB"}]
    with get_session_factory()() as session:
        video = make_video()
        session.add(video)
        session.flush()
        moment = make_moment(video, signals=signals)
        session.add(moment)
        session.flush()
        session.expire_all()
        loaded = session.get(Moment, moment.id)
        assert loaded is not None
        assert loaded.signals == signals
        session.rollback()


@pytest.mark.parametrize(
    "overrides",
    [
        {"status": "bogus"},
        {"start_seconds": -0.5},
        {"start_seconds": 17.0, "end_seconds": 17.0},
        {"suggested_start_seconds": -1.0},
        {"suggested_start_seconds": 17.0, "suggested_end_seconds": 12.0},
    ],
)
def test_the_database_refuses_a_moment_that_makes_no_sense(overrides: dict[str, object]) -> None:
    with get_session_factory()() as session:
        video = make_video()
        session.add(video)
        session.flush()
        session.add(make_moment(video, **overrides))
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()


def test_an_accepted_moment_points_at_its_clip() -> None:
    with get_session_factory()() as session:
        video = make_video()
        session.add(video)
        session.flush()
        clip = Clip(video_id=video.id, name="Cheering", start_seconds=12.0, end_seconds=17.0)
        session.add(clip)
        session.flush()
        moment = make_moment(video, status="accepted", clip_id=clip.id)
        session.add(moment)
        session.flush()
        session.refresh(moment)
        assert (moment.status, moment.clip_id) == ("accepted", clip.id)
        session.rollback()


def test_a_moment_needs_an_existing_clip() -> None:
    with get_session_factory()() as session:
        video = make_video()
        session.add(video)
        session.flush()
        session.add(make_moment(video, clip_id=uuid.uuid4()))
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()


def test_the_search_vector_is_computed_from_the_words() -> None:
    with get_session_factory()() as session:
        video = make_video()
        session.add(video)
        session.flush()
        session.add(TranscriptSegment(video_id=video.id, start_seconds=3.0, end_seconds=5.5, content="Look at the Dolphins!"))
        session.flush()
        query = sqlalchemy.select(TranscriptSegment.content).where(
            TranscriptSegment.search_vector.op("@@")(sqlalchemy.func.websearch_to_tsquery("simple", "dolphins"))
        )
        assert session.scalars(query).all() == ["Look at the Dolphins!"]
        session.rollback()


def test_the_cleanup_between_tests_copes_with_moments_and_segments(clean_library: None) -> None:
    # The rows are committed on purpose: the fixture's cleanup must be able to remove them.
    with get_session_factory()() as session:
        video = make_video()
        session.add(video)
        session.flush()
        clip = Clip(video_id=video.id, name="Cheering", start_seconds=12.0, end_seconds=17.0)
        session.add(clip)
        session.flush()
        session.add(make_moment(video, status="accepted", clip_id=clip.id))
        session.add(TranscriptSegment(video_id=video.id, start_seconds=0.0, end_seconds=1.0, content="hello"))
        session.commit()


def test_no_test_left_moments_or_segments_behind() -> None:
    with get_engine().connect() as connection:
        assert connection.execute(sqlalchemy.text("SELECT count(*) FROM moments")).scalar_one() == 0
        assert connection.execute(sqlalchemy.text("SELECT count(*) FROM transcript_segments")).scalar_one() == 0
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
- `docker compose run --rm backend pytest -q tests/test_moment_model.py tests/test_models.py tests/test_migrations.py tests/test_clip_model.py`: exit code 0, and the last line of the output contains `43 passed`. (Before this task `tests/test_moment_model.py` does not exist.)
