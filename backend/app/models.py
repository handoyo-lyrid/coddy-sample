"""The database tables as SQLAlchemy models.

A change here needs a migration in `backend/migrations/versions/`.
"""
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, Boolean, CheckConstraint, DateTime, Double, ForeignKey, Identity, Index, Integer, Text, Uuid, func, text
from sqlalchemy.dialects.postgresql import JSONB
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
    """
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
