# 032: Export a clip in the background

## Goal
When a person creates a clip, the API puts a job of the kind `export_clip` into the queue. Nothing handles that job yet, so a clip stays in the state `processing` for ever. This task adds the handler: the worker cuts the clip out of the video's original, stores the new file in the object storage, and marks the clip `ready`. It also adds what happens when the export fails for good, and the tests, among them the one this whole job is measured by: seconds 10 to 20 of an uploaded video come out as a ten second clip with video and audio.

## Context
- All job handlers live in `backend/app/processing.py`. Read it first. `process_video` and `process_video_failed` are the patterns to imitate: a handler takes the session and the job's payload; a failure handler also takes the error text; both are registered in the dictionaries `HANDLERS` and `FAILURE_HANDLERS` at the end of the file. The worker (`backend/app/worker.py`) looks handlers up there. You do not change the worker.
- What the worker does with errors, so you know what the handler may raise: `MediaError` fails the job at once; any other exception is tried again later, up to the job's limit; when the job fails for good, the worker calls the failure handler of its kind with the error text.
- `make_clip(source, info, start_seconds, length_seconds, output)` in `backend/app/media.py` does the cutting. `original_url(video)` in `processing.py` gives a URL that ffmpeg can read the original from. `probe(source)` reads the facts about a video file or URL.
- The original is only read. The clip is a new object in the storage with the key `clips/{clip id}.mp4`.

## Files

### Change `backend/app/processing.py`
Five changes.

1. The module docstring becomes: `"""Job handlers: turn an uploaded video into a library entry, and export a clip a person asked for."""`
2. Imports: `from app.media import make_preview, make_thumbnail, probe` becomes `from app.media import make_clip, make_preview, make_thumbnail, probe`, and `from app.models import Video` becomes `from app.models import Clip, Video`.
3. Under the line `MAX_VIDEO_ERROR_LENGTH = 500` add `MAX_CLIP_ERROR_LENGTH = 500`.
4. Add two functions after `process_video_failed` and before the line that starts with `HANDLERS:`.

   **`export_clip(session: Session, payload: dict[str, Any]) -> None`**. Steps, in this order:

   1. `clip = session.get(Clip, uuid.UUID(payload["clip_id"]))`. If there is none, return without doing anything.
   2. `video = session.get(Video, clip.video_id)`, `source = original_url(video)`, `info = probe(source)`.
   3. `key = f"clips/{clip.id}.mp4"`.
   4. Inside `with tempfile.TemporaryDirectory() as folder:`
      - `output = Path(folder) / "clip.mp4"`
      - `make_clip(source, info, clip.start_seconds, clip.end_seconds - clip.start_seconds, output)`
      - `exported = probe(str(output))`
      - `size_bytes = output.stat().st_size`
      - upload the file: `get_s3_client().upload_file(str(output), get_settings().s3_bucket, key, ExtraArgs={"ContentType": "video/mp4"})`
   5. After the `with` block set on the clip: `export_key = key`, `duration_seconds = exported.duration_seconds`, `width = exported.width`, `height = exported.height`, `size_bytes = size_bytes`, `status = "ready"`, `error = None`. Then `session.commit()`.

   It catches no exception. Its docstring says: what it does; that the original is read through a presigned URL and never changed and the clip is a new object; that the exported file is probed, so the stored length, picture size and size in bytes are those of the file a person will download; that a job for a clip that no longer exists does nothing; and that it raises whatever the media calls raise, and the worker decides what that means.

   **`export_clip_failed(session: Session, payload: dict[str, Any], message: str) -> None`**: get the clip the same way; if there is none, return. Otherwise set `status = "failed"` and `error = message[:MAX_CLIP_ERROR_LENGTH]`, and commit. Docstring: mark the clip failed, keeping only the first `MAX_CLIP_ERROR_LENGTH` characters of the reason.

5. Register both. `HANDLERS` gets the entry `"export_clip": export_clip` after its `"process_video"` entry, and `FAILURE_HANDLERS` gets `"export_clip": export_clip_failed` after its `"process_video"` entry.

Do not change `original_url`, `process_video` or `process_video_failed`.

### Create `backend/tests/test_clip_export.py`
Exactly this content:

```python
import json
import subprocess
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
from app.models import Clip, Job, Video
from app.storage import get_s3_client
from tests.clips import make_phone_clip, make_plain_clip

pytestmark = pytest.mark.usefixtures("clean_library")

client = TestClient(app)


@pytest.fixture
def session() -> Iterator[Session]:
    """A database session for running the worker's steps by hand."""
    with get_session_factory()() as session:
        yield session


def ready_video(session: Session, data: bytes, filename: str) -> str:
    """Upload the bytes through the API, let the worker process them, and return the video's id."""
    started = client.post("/api/videos", json={"filename": filename, "size_bytes": len(data)}).json()
    video_id = started["video"]["id"]
    size = started["part_size"]
    for number in range(1, started["part_count"] + 1):
        part = data[(number - 1) * size : number * size]
        assert client.put(f"/api/videos/{video_id}/parts/{number}", content=part).status_code == 204
    assert client.post(f"/api/videos/{video_id}/complete").status_code == 200
    assert worker.run_once(session, "test-worker") is True
    assert client.get(f"/api/videos/{video_id}").json()["status"] == "ready"
    return video_id


def new_clip(video_id: str, start_seconds: float, end_seconds: float) -> str:
    """Ask the API for a clip of the video and return the clip's id."""
    body = {"video_id": video_id, "name": "First steps", "start_seconds": start_seconds, "end_seconds": end_seconds}
    response = client.post("/api/clips", json=body)
    assert response.status_code == 201
    return response.json()["id"]


def stored(key: str, folder: Path) -> Path:
    """Fetch an object from the storage into the folder and return the file."""
    path = folder / key.replace("/", "_")
    get_s3_client().download_file(get_settings().s3_bucket, key, str(path))
    return path


def stream_kinds(path: Path) -> set[str]:
    """Return the kinds of streams ffprobe finds in the file, for example {"video", "audio"}."""
    command = ["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", str(path)]
    data = json.loads(subprocess.run(command, capture_output=True, text=True, check=True).stdout)
    return {stream["codec_type"] for stream in data["streams"]}


def export_jobs() -> list[Job]:
    """Return the export jobs in the queue, oldest first."""
    with get_session_factory()() as other:
        return list(other.execute(sqlalchemy.select(Job).where(Job.kind == "export_clip").order_by(Job.id)).scalars())


def test_seconds_10_to_20_of_an_uploaded_video_are_exported_as_ten_seconds_with_video_and_audio(
    session: Session, tmp_path: Path
) -> None:
    video_id = ready_video(session, make_plain_clip(tmp_path / "long.mp4", seconds=22).read_bytes(), "holiday.mp4")
    clip_id = new_clip(video_id, 10, 20)
    assert client.get(f"/api/clips/{clip_id}").json()["status"] == "processing"

    assert worker.run_once(session, "test-worker") is True

    clip = client.get(f"/api/clips/{clip_id}").json()
    assert (clip["status"], clip["error"]) == ("ready", None)
    assert abs(clip["duration_seconds"] - 10.0) < 0.5
    assert (clip["width"], clip["height"]) == (640, 360)
    assert clip["file_url"] == f"/api/clips/{clip_id}/file"

    exported = stored(f"clips/{clip_id}.mp4", tmp_path)
    assert clip["size_bytes"] == exported.stat().st_size
    info = probe(str(exported))
    assert abs(info.duration_seconds - 10.0) < 0.5
    assert info.video_codec == "h264"
    assert stream_kinds(exported) == {"video", "audio"}

    assert [(job.status, job.attempts) for job in export_jobs()] == [("succeeded", 1)]
    assert worker.run_once(session, "test-worker") is False


def test_the_original_is_not_changed_by_an_export(session: Session, tmp_path: Path) -> None:
    data = make_plain_clip(tmp_path / "plain.mp4", seconds=3).read_bytes()
    video_id = ready_video(session, data, "plain.mp4")
    new_clip(video_id, 1, 2)
    assert worker.run_once(session, "test-worker") is True
    with get_session_factory()() as other:
        video = other.get(Video, uuid.UUID(video_id))
        assert video is not None
        assert stored(video.original_key, tmp_path).read_bytes() == data


def test_a_clip_of_phone_footage_is_exported_upright(session: Session, tmp_path: Path) -> None:
    video_id = ready_video(session, make_phone_clip(tmp_path / "phone.mov", seconds=4).read_bytes(), "IMG_0042.MOV")
    clip_id = new_clip(video_id, 1, 3)
    assert worker.run_once(session, "test-worker") is True
    clip = client.get(f"/api/clips/{clip_id}").json()
    assert (clip["status"], clip["width"], clip["height"]) == ("ready", 360, 640)
    assert clip["duration_seconds"] == pytest.approx(2.0, abs=0.3)
    exported = probe(str(stored(f"clips/{clip_id}.mp4", tmp_path)))
    assert (exported.video_codec, exported.rotation, exported.recorded_at) == ("h264", 0, None)


def test_an_export_error_is_retried_before_the_clip_fails(
    session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*args: Any) -> None:
        raise TranscodeError("ffmpeg failed: boom")

    video_id = ready_video(session, make_plain_clip(tmp_path / "plain.mp4", seconds=3).read_bytes(), "plain.mp4")
    monkeypatch.setattr(processing, "make_clip", broken)
    clip_id = new_clip(video_id, 1, 2)

    assert worker.run_once(session, "test-worker") is True
    assert [(job.status, job.attempts) for job in export_jobs()] == [("queued", 1)]
    assert client.get(f"/api/clips/{clip_id}").json()["status"] == "processing"

    with get_engine().begin() as connection:
        connection.execute(sqlalchemy.text("UPDATE jobs SET run_after = now(), max_attempts = 2"))
    assert worker.run_once(session, "test-worker") is True

    assert [(job.status, job.attempts) for job in export_jobs()] == [("failed", 2)]
    clip = client.get(f"/api/clips/{clip_id}").json()
    assert (clip["status"], clip["error"]) == ("failed", "TranscodeError: ffmpeg failed: boom")
    assert clip["file_url"] is None


def test_a_long_error_is_cut_short(session: Session) -> None:
    with get_session_factory()() as other:
        video = Video(filename="a.mov", size_bytes=1, original_key="originals/x/original.mov", part_size=1)
        other.add(video)
        other.flush()
        clip = Clip(video_id=video.id, name="Long story", start_seconds=0.0, end_seconds=1.0)
        other.add(clip)
        other.commit()
        clip_id = clip.id
    processing.export_clip_failed(session, {"clip_id": str(clip_id)}, "x" * 2000)
    with get_session_factory()() as other:
        saved = other.get(Clip, clip_id)
        assert saved is not None
        assert (saved.status, saved.error) == ("failed", "x" * 500)


def test_a_job_for_a_clip_that_is_gone_succeeds_quietly(session: Session) -> None:
    jobqueue.enqueue(session, "export_clip", {"clip_id": str(uuid.uuid4())})
    session.commit()
    assert worker.run_once(session, "test-worker") is True
    assert [job.status for job in export_jobs()] == ["succeeded"]
    processing.export_clip_failed(session, {"clip_id": str(uuid.uuid4())}, "nothing to mark")
```

## Constraints
- Python 3.13. No new dependencies.
- New lines you write are at most 110 characters long. The test file this spec gives complete contains a few longer lines; keep those as given.
- Do not create or change any file other than the two named above and your report. In particular do not change `backend/app/worker.py`, `backend/app/media.py`, `backend/app/clips.py` or `backend/tests/test_processing.py`.
- The handler writes its temporary file only inside the `tempfile.TemporaryDirectory()`. It never downloads the original to disk and never reads a video into memory.

## Settings
- runMinutes: 9
- reason: this machine has no dispatcher, so the supervisor starts the coder in the foreground, and its tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order. Do not run the whole test suite; the supervisor does that.

- `docker compose build backend`: exit code 0.
- `docker compose run --rm backend pytest -q tests/test_clip_export.py tests/test_processing.py tests/test_documentation.py`: exit code 0, and the last line of the output contains `31 passed`. (Before this task `tests/test_clip_export.py` does not exist.) It takes about a minute.
