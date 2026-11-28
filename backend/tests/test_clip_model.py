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
