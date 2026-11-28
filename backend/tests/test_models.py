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
