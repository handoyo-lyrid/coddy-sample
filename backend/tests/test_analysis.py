import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
import sqlalchemy
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app import worker
from app.config import get_settings
from app.db import get_engine, get_session_factory
from app.main import app
from app.models import Job, Moment, TranscriptSegment, Video
from app.storage import get_s3_client
from tests.clips import MOMENTS_CROWD, MOMENTS_LOUD, make_moments_clip, make_plain_clip, make_silent_clip

pytestmark = pytest.mark.usefixtures("clean_library")

client = TestClient(app)


@pytest.fixture
def session() -> Iterator[Session]:
    """A database session for running the worker's steps by hand."""
    with get_session_factory()() as session:
        yield session


def upload(path: Path) -> str:
    """Upload the file through the API and return the new video's id; it is then waiting to be processed."""
    data = path.read_bytes()
    started = client.post("/api/videos", json={"filename": path.name, "size_bytes": len(data)}).json()
    video_id = started["video"]["id"]
    size = started["part_size"]
    for number in range(1, started["part_count"] + 1):
        part = data[(number - 1) * size : number * size]
        assert client.put(f"/api/videos/{video_id}/parts/{number}", content=part).status_code == 204
    assert client.post(f"/api/videos/{video_id}/complete").status_code == 200
    return video_id


def video_row(video_id: str) -> Video:
    """The video's row as the database has it now."""
    with get_session_factory()() as other:
        video = other.get(Video, uuid.UUID(video_id))
        assert video is not None
        return video


def moments_of(video_id: str) -> list[Moment]:
    """The video's moments, best first."""
    with get_session_factory()() as other:
        statement = sqlalchemy.select(Moment).where(Moment.video_id == uuid.UUID(video_id)).order_by(Moment.rank)
        return list(other.scalars(statement))


def segments_of(video_id: str) -> list[TranscriptSegment]:
    """The video's transcript segments, in order."""
    with get_session_factory()() as other:
        statement = sqlalchemy.select(TranscriptSegment).where(TranscriptSegment.video_id == uuid.UUID(video_id))
        return list(other.scalars(statement.order_by(TranscriptSegment.start_seconds)))


def jobs(kind: str) -> list[Job]:
    """The jobs of this kind, oldest first."""
    with get_session_factory()() as other:
        return list(other.scalars(sqlalchemy.select(Job).where(Job.kind == kind).order_by(Job.id)))


def overlaps(moment: Moment, span: tuple[float, float]) -> bool:
    """Whether the moment and the span, in seconds, share any time."""
    return moment.start_seconds < span[1] and span[0] < moment.end_seconds


def test_processing_a_video_queues_its_analysis(session: Session, tmp_path: Path) -> None:
    video_id = upload(make_plain_clip(tmp_path / "plain.mp4"))
    assert worker.run_once(session, "test-worker") is True
    assert video_row(video_id).analysis_status == "queued"
    assert [(job.status, job.payload) for job in jobs("analyse_video")] == [("queued", {"video_id": video_id})]


def test_the_known_loud_segment_of_a_generated_video_becomes_a_candidate(session: Session, tmp_path: Path) -> None:
    video_id = upload(make_moments_clip(tmp_path / "moments.mp4"))
    assert worker.run_once(session, "test-worker") is True
    assert worker.run_once(session, "test-worker") is True

    video = video_row(video_id)
    assert (video.status, video.analysis_status, video.analysis_error) == ("ready", "done", None)
    assert video.transcript_language == "en"
    moments = moments_of(video_id)
    assert [moment.rank for moment in moments] == list(range(1, len(moments) + 1))
    assert [moment.score for moment in moments] == sorted((moment.score for moment in moments), reverse=True)
    loud = [moment for moment in moments if overlaps(moment, MOMENTS_LOUD)]
    assert len(loud) == 1
    assert "Loud:" in loud[0].reason
    assert "loud" in [signal["kind"] for signal in loud[0].signals]
    crowd = [moment for moment in moments if overlaps(moment, MOMENTS_CROWD)]
    assert any("cheering, applause or laughter" in moment.reason for moment in crowd)
    assert any("dolphins" in moment.reason.lower() for moment in moments)
    for moment in moments:
        assert moment.status == "suggested"
        assert (moment.start_seconds, moment.end_seconds) == (moment.suggested_start_seconds, moment.suggested_end_seconds)
        assert 0 <= moment.start_seconds < moment.end_seconds <= video.duration_seconds + 0.1
        assert 0 < moment.score <= 1
    assert "dolphins" in " ".join(segment.content for segment in segments_of(video_id)).lower()
    assert [job.status for job in jobs("analyse_video")] == ["succeeded"]


def test_a_video_without_sound_is_analysed_from_its_picture_alone(session: Session, tmp_path: Path) -> None:
    video_id = upload(make_silent_clip(tmp_path / "silent.mp4"))
    assert worker.run_once(session, "test-worker") is True
    assert worker.run_once(session, "test-worker") is True
    video = video_row(video_id)
    assert (video.analysis_status, video.transcript_language) == ("done", None)
    assert moments_of(video_id) == []
    assert segments_of(video_id) == []


def test_without_the_speech_model_the_analysis_goes_on_without_speech(
    session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "transcribe_model_dir", str(tmp_path / "no-model-here"))
    video_id = upload(make_moments_clip(tmp_path / "moments.mp4"))
    assert worker.run_once(session, "test-worker") is True
    assert worker.run_once(session, "test-worker") is True
    video = video_row(video_id)
    assert (video.analysis_status, video.transcript_language) == ("done", None)
    assert segments_of(video_id) == []
    assert any(overlaps(moment, MOMENTS_LOUD) for moment in moments_of(video_id))


def test_analysis_of_one_video_can_fail_without_blocking_the_others(session: Session, tmp_path: Path) -> None:
    broken_id = upload(make_plain_clip(tmp_path / "broken.mp4"))
    working_id = upload(make_plain_clip(tmp_path / "working.mp4"))
    assert worker.run_once(session, "test-worker") is True
    assert worker.run_once(session, "test-worker") is True
    # The first video's preview disappears, so ffmpeg cannot read it. One attempt only, so that the
    # failure is final at once instead of after the retry delays.
    get_s3_client().delete_object(Bucket=get_settings().s3_bucket, Key=f"previews/{broken_id}.mp4")
    with get_engine().begin() as connection:
        connection.execute(sqlalchemy.text("UPDATE jobs SET max_attempts = 1 WHERE kind = 'analyse_video'"))

    assert worker.run_once(session, "test-worker") is True
    assert worker.run_once(session, "test-worker") is True

    broken = video_row(broken_id)
    assert (broken.status, broken.analysis_status) == ("ready", "failed")
    assert broken.analysis_error
    assert video_row(working_id).analysis_status == "done"
    assert [job.status for job in jobs("analyse_video")] == ["failed", "succeeded"]
    assert worker.run_once(session, "test-worker") is False


def test_a_video_without_a_preview_fails_its_analysis_at_once(session: Session) -> None:
    with get_session_factory()() as other:
        video = Video(filename="x.mp4", size_bytes=1, original_key="originals/x", part_size=1, status="ready")
        other.add(video)
        other.flush()
        other.add(Job(kind="analyse_video", payload={"video_id": str(video.id)}))
        other.commit()
        video_id = str(video.id)
    assert worker.run_once(session, "test-worker") is True
    row = video_row(video_id)
    assert (row.analysis_status, row.analysis_error) == ("failed", "the video has no preview to analyse")
    assert [(job.status, job.attempts) for job in jobs("analyse_video")] == [("failed", 1)]


def test_an_analysis_job_for_a_video_that_is_gone_succeeds_quietly(session: Session) -> None:
    with get_session_factory()() as other:
        other.add(Job(kind="analyse_video", payload={"video_id": str(uuid.uuid4())}))
        other.commit()
    assert worker.run_once(session, "test-worker") is True
    assert [job.status for job in jobs("analyse_video")] == ["succeeded"]
