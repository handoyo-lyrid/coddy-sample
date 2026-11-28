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
