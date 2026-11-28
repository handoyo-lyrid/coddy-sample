import threading
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import sqlalchemy
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app import jobqueue, processing, worker
from app.config import get_settings
from app.db import get_engine, get_session_factory
from app.main import app
from app.media import TranscodeError, probe
from app.models import Job, Video
from app.storage import get_s3_client
from tests.clips import make_phone_clip, make_plain_clip

pytestmark = pytest.mark.usefixtures("clean_library")

client = TestClient(app)


@pytest.fixture
def session() -> Iterator[Session]:
    with get_session_factory()() as session:
        yield session


def upload(data: bytes, filename: str) -> str:
    started = client.post("/api/videos", json={"filename": filename, "size_bytes": len(data)}).json()
    video_id = started["video"]["id"]
    size = started["part_size"]
    for number in range(1, started["part_count"] + 1):
        part = data[(number - 1) * size : number * size]
        assert client.put(f"/api/videos/{video_id}/parts/{number}", content=part).status_code == 204
    assert client.post(f"/api/videos/{video_id}/complete").status_code == 200
    return video_id


def row(video_id: str) -> Video:
    with get_session_factory()() as other:
        video = other.get(Video, uuid.UUID(video_id))
        assert video is not None
        return video


def jobs() -> list[Job]:
    with get_session_factory()() as other:
        return list(other.execute(sqlalchemy.select(Job).order_by(Job.id)).scalars())


def stored(key: str, folder: Path) -> Path:
    path = folder / key.replace("/", "_")
    get_s3_client().download_file(get_settings().s3_bucket, key, str(path))
    return path


def test_an_uploaded_clip_appears_in_the_library_with_duration_thumbnail_and_preview(session: Session, tmp_path: Path) -> None:
    video_id = upload(make_plain_clip(tmp_path / "plain.mp4").read_bytes(), "holiday.mp4")
    assert client.get(f"/api/videos/{video_id}").json()["status"] == "processing"

    assert worker.run_once(session, "test-worker") is True

    video = client.get(f"/api/videos/{video_id}").json()
    assert video["status"] == "ready"
    assert video["error"] is None
    assert video["duration_seconds"] == pytest.approx(3.0, abs=0.1)
    assert (video["width"], video["height"]) == (640, 360)
    assert video["recorded_at"] == "2026-07-04T10:20:30Z"
    assert video["thumbnail_url"] == f"/api/videos/{video_id}/thumbnail"
    assert video["preview_url"] == f"/api/videos/{video_id}/preview"
    assert client.get("/api/videos").json() == {"items": [video], "total": 1}

    saved = row(video_id)
    assert (saved.thumbnail_key, saved.preview_key) == (f"thumbnails/{video_id}.jpg", f"previews/{video_id}.mp4")
    preview = probe(str(stored(saved.preview_key, tmp_path)))
    assert (preview.video_codec, preview.width, preview.height) == ("h264", 640, 360)
    assert preview.duration_seconds == pytest.approx(3.0, abs=0.2)
    assert preview.has_audio is True
    assert stored(saved.thumbnail_key, tmp_path).read_bytes()[:2] == b"\xff\xd8"

    assert [(job.kind, job.status, job.attempts) for job in jobs()] == [
        ("process_video", "succeeded", 1),
        ("analyse_video", "queued", 0),
    ]
    assert row(video_id).analysis_status == "queued"


def test_phone_footage_is_processed_upright(session: Session, tmp_path: Path) -> None:
    video_id = upload(make_phone_clip(tmp_path / "phone.mov").read_bytes(), "IMG_0042.MOV")

    assert worker.run_once(session, "test-worker") is True

    video = client.get(f"/api/videos/{video_id}").json()
    assert video["status"] == "ready"
    assert (video["width"], video["height"]) == (360, 640)
    assert video["duration_seconds"] == pytest.approx(3.0, abs=0.1)
    assert video["recorded_at"] == "2026-07-04T10:20:30Z"
    saved = row(video_id)
    assert (saved.video_codec, saved.rotation, saved.has_audio, saved.is_hdr) == ("hevc", 90, True, False)
    preview = probe(str(stored(saved.preview_key, tmp_path)))
    assert (preview.video_codec, preview.width, preview.height, preview.rotation) == ("h264", 360, 640, 0)


def test_the_original_is_not_changed_by_processing(session: Session, tmp_path: Path) -> None:
    data = make_plain_clip(tmp_path / "plain.mp4", seconds=1).read_bytes()
    video_id = upload(data, "plain.mp4")
    worker.run_once(session, "test-worker")
    saved = row(video_id)
    assert saved.status == "ready"
    assert stored(saved.original_key, tmp_path).read_bytes() == data


def test_a_file_that_is_not_a_video_fails_at_once(session: Session) -> None:
    video_id = upload(b"these are my holiday notes, not a video", "notes.mp4")

    assert worker.run_once(session, "test-worker") is True

    video = client.get(f"/api/videos/{video_id}").json()
    assert (video["status"], video["error"]) == ("failed", "ffprobe could not read the file")
    assert video["thumbnail_url"] is None and video["preview_url"] is None
    assert [(job.status, job.attempts, job.last_error) for job in jobs()] == [("failed", 1, "ffprobe could not read the file")]


def test_a_processing_error_is_retried_before_the_video_fails(session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*args: Any) -> None:
        raise TranscodeError("ffmpeg failed: boom")

    monkeypatch.setattr(processing, "make_preview", broken)
    video_id = upload(make_plain_clip(tmp_path / "plain.mp4", seconds=1).read_bytes(), "plain.mp4")

    assert worker.run_once(session, "test-worker") is True
    assert [(job.status, job.attempts) for job in jobs()] == [("queued", 1)]
    assert row(video_id).status == "processing"
    assert worker.run_once(session, "test-worker") is False

    with get_engine().begin() as connection:
        connection.execute(sqlalchemy.text("UPDATE jobs SET run_after = now(), max_attempts = 2"))
    assert worker.run_once(session, "test-worker") is True

    assert [(job.status, job.attempts) for job in jobs()] == [("failed", 2)]
    failed = row(video_id)
    assert (failed.status, failed.error) == ("failed", "TranscodeError: ffmpeg failed: boom")


def test_an_unknown_kind_of_job_fails_without_retry(session: Session) -> None:
    jobqueue.enqueue(session, "nonsense")
    session.commit()
    assert worker.run_once(session, "test-worker") is True
    assert [(job.status, job.last_error) for job in jobs()] == [("failed", "unknown job kind: nonsense")]


def test_a_job_for_a_video_that_is_gone_succeeds_quietly(session: Session) -> None:
    jobqueue.enqueue(session, "process_video", {"video_id": str(uuid.uuid4())})
    session.commit()
    assert worker.run_once(session, "test-worker") is True
    assert [job.status for job in jobs()] == ["succeeded"]


def test_the_worker_loop_requeues_stranded_jobs_runs_them_and_stops(session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    stop = threading.Event()
    seen: list[dict[str, Any]] = []

    def handler(job_session: Session, payload: dict[str, Any]) -> None:
        seen.append(payload)
        if len(seen) == 2:
            stop.set()

    monkeypatch.setitem(processing.HANDLERS, "example", handler)
    jobqueue.enqueue(session, "example", {"n": 1})
    jobqueue.enqueue(session, "example", {"n": 2})
    session.commit()
    stranded = jobqueue.claim(session, "a-worker-that-died")
    assert stranded is not None

    worker.run_forever(stop, get_session_factory(), "test-worker")

    assert sorted(payload["n"] for payload in seen) == [1, 2]
    assert [job.status for job in jobs()] == ["succeeded", "succeeded"]
