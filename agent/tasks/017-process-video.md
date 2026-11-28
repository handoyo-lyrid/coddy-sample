# 017: Process an uploaded video, and the worker that runs jobs

## Goal
After an upload completes, a background job turns the original into a library entry: it reads the video's facts, makes a thumbnail and a preview, stores both, and marks the video `ready`. This task adds that job (`backend/app/processing.py`) and the worker that takes jobs from the queue and runs them (`backend/app/worker.py`). Its first test is the one the whole job is measured by: upload a generated clip, run the worker, find the clip in the library with the right duration, a thumbnail and a preview.

## Context
- Nothing is installed on the host. Python and ffmpeg run only in containers. Do not run `pip`, `python`, `node` or `ffmpeg` on the host.
- Existing code you use and do not change:
  - `backend/app/media.py`: `probe(source) -> MediaInfo`, `make_thumbnail(source, info, output)`, `make_preview(source, info, output)`, and the exceptions `MediaError` (the file is not a usable video: do not retry) and `TranscodeError` (ffmpeg failed: may be temporary).
  - `backend/app/jobqueue.py`: `claim(session, worker)` returns a `Job` or `None`; `succeed(session, job)`; `fail(session, job, error, retry=True)` returns the job's new status, `"queued"` when it will be tried again and `"failed"` when it will not; `requeue_running(session)` returns how many jobs it put back. These four commit by themselves.
  - `backend/app/models.py`: `Video` and `Job`. `backend/app/storage.py`: `get_s3_client()`. `backend/app/config.py`: `get_settings().s3_bucket`. `backend/app/db.py`: `get_session_factory()`.
- The original is never downloaded and never changed. ffprobe and ffmpeg read it straight from the object store through a "presigned URL": `get_s3_client().generate_presigned_url("get_object", Params={"Bucket": bucket, "Key": key}, ExpiresIn=seconds)` returns an `http://` URL that works without credentials for that many seconds. Pass that URL as `source`.
- Storing a local file in the object store: `get_s3_client().upload_file(str(path), bucket, key, ExtraArgs={"ContentType": "image/jpeg"})`.
- Job payloads for the kind `process_video` look like `{"video_id": "<uuid as text>"}`.
- The worker is generic: it looks the job's `kind` up in two dictionaries in `processing.py`. It must read them as `processing.HANDLERS` and `processing.FAILURE_HANDLERS` at the time of each job (`from app import processing`), because the tests add entries.
- In `processing.py` import the media functions by name (`from app.media import make_preview, make_thumbnail, probe`) and call them by those names; the tests replace `processing.make_preview`.
- The test file below is given complete. It is the definition of done. Do not change it.

## Files
Use LF line endings and no byte-order mark in every file. Create and edit files with your file tool. If your file tool fails, you may write a file through the shell, but then check that it has LF line endings, no byte-order mark and only ASCII characters. Do not use git to restore or change files.

### Create `backend/app/processing.py`
Constants: `PRESIGN_SECONDS = 6 * 3600` and `MAX_VIDEO_ERROR_LENGTH = 500`.

- `original_url(video: Video) -> str`: the presigned URL for `video.original_key`, valid for `PRESIGN_SECONDS`.

- `process_video(session: Session, payload: dict[str, Any]) -> None`, in this order:
  1. `video = session.get(Video, uuid.UUID(payload["video_id"]))`. If it is `None`, return: there is nothing to do.
  2. `source = original_url(video)` and `info = probe(source)`.
  3. In a `tempfile.TemporaryDirectory()`: `make_thumbnail(source, info, <folder>/thumbnail.jpg)`, then `make_preview(source, info, <folder>/preview.mp4)`, then store the thumbnail under the key `thumbnails/{video.id}.jpg` with content type `image/jpeg` and the preview under `previews/{video.id}.mp4` with content type `video/mp4`.
  4. Copy onto the video: `duration_seconds`, `width`, `height`, `rotation`, `video_codec`, `has_audio`, `is_hdr` and `recorded_at` from `info`; `thumbnail_key` and `preview_key`; `status = "ready"`; `error = None`. Commit.
  It catches no exceptions: the worker decides what an error means.

- `process_video_failed(session: Session, payload: dict[str, Any], message: str) -> None`: gets the video the same way; if it exists, sets `status = "failed"` and `error` to the first `MAX_VIDEO_ERROR_LENGTH` characters of `message`, and commits.

- Two module-level dictionaries:

  ```python
  HANDLERS: dict[str, Callable[[Session, dict[str, Any]], None]] = {"process_video": process_video}
  FAILURE_HANDLERS: dict[str, Callable[[Session, dict[str, Any], str], None]] = {"process_video": process_video_failed}
  ```

### Create `backend/app/worker.py`
Module-level: `POLL_SECONDS = 1.0` and `logger = logging.getLogger("moments.worker")`.

- `give_up(session: Session, job: Job, message: str) -> None`: looks `job.kind` up in `processing.FAILURE_HANDLERS`; if there is an entry, calls it with `(session, job.payload, message)`.

- `run_once(session: Session, worker: str) -> bool`: runs at most one job. Returns `False` when there was no job to claim and `True` otherwise. In this order:
  1. `job = jobqueue.claim(session, worker)`. If `None`: return `False`.
  2. Looks `job.kind` up in `processing.HANDLERS`. If there is no entry: `jobqueue.fail(session, job, f"unknown job kind: {job.kind}", retry=False)` and return `True`.
  3. Calls the handler with `(session, job.payload)` inside `try`:
     - on `MediaError as exc`: `session.rollback()`, then `jobqueue.fail(session, job, str(exc), retry=False)`, then `give_up(session, job, str(exc))`;
     - on any other `Exception as exc`: `session.rollback()`, then with `message = f"{type(exc).__name__}: {exc}"` call `jobqueue.fail(session, job, message)`; only if that returns `"failed"`, call `give_up(session, job, message)`;
     - when the handler returns normally: `jobqueue.succeed(session, job)`.
     The `MediaError` clause must come before the general one.
  4. Return `True`.
  Log one line with `logger.info` when a job starts and one when it ends (job id, kind, outcome). Never log the payload.

- `run_forever(stop: threading.Event, session_factory: sessionmaker[Session], worker: str) -> None`:
  1. Opens a session with `with session_factory() as session:` and calls `jobqueue.requeue_running(session)`. (With a single worker, a job still marked running at start-up was left behind by a crash.)
  2. Loops until `stop.is_set()`: opens a new session, calls `run_once(session, worker)`; if that returned `False`, waits with `stop.wait(POLL_SECONDS)`.

- `main() -> None`: configures logging with `logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")`; creates a `threading.Event`; makes `SIGTERM` and `SIGINT` set it (`signal.signal(signal.SIGTERM, lambda *_: stop.set())`); calls `run_forever(stop, get_session_factory(), f"worker-{socket.gethostname()}")`.

- At the end of the file: `if __name__ == "__main__": main()`. The worker is started with `python -m app.worker`.

### Create `backend/tests/test_processing.py`
Exactly:

```python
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

    assert [(job.kind, job.status, job.attempts) for job in jobs()] == [("process_video", "succeeded", 1)]
    assert worker.run_once(session, "test-worker") is False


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
```

## Examples
A plain 3-second clip uploaded as `holiday.mp4`:

```
before the job:  GET /api/videos/<id>  ->  "status": "processing", "duration_seconds": null, "thumbnail_url": null
run_once(session, "worker-1") returns True
after the job:   GET /api/videos/<id>  ->  "status": "ready", "duration_seconds": 3.0, "width": 640, "height": 360,
                 "recorded_at": "2026-07-04T10:20:30Z", "thumbnail_url": "/api/videos/<id>/thumbnail", "preview_url": "/api/videos/<id>/preview"
object store:    thumbnails/<id>.jpg and previews/<id>.mp4 exist; originals/<id>/original.mp4 is byte for byte what was uploaded
jobs table:      status "succeeded", attempts 1
```

A text file uploaded as `notes.mp4`: `probe` raises `MediaError("ffprobe could not read the file")`; the job ends as `failed` after 1 attempt, and the video has `"status": "failed", "error": "ffprobe could not read the file"`.

A `TranscodeError("ffmpeg failed: boom")` on the first of three attempts: the job goes back to `queued` and the video stays `processing`. On the last attempt the job ends as `failed` and the video has `"error": "TranscodeError: ffmpeg failed: boom"`.

## Constraints
- Python 3.13. Standard library, SQLAlchemy and the existing app modules only. No new dependency; do not change `backend/requirements.in` or `backend/requirements.txt`.
- Do not change `media.py`, `jobqueue.py`, `videos.py`, `schemas.py`, `models.py`, `storage.py` or `db.py`.
- Do not add a `worker` service to `compose.yaml`; that is a later task.
- Type hints on every function you write. No comments that restate the code.
- Do not change the test file after creating it. If you believe a test is wrong, say so in your report and stop.
- Do not create or change any file other than the three named above and your report. In particular do not change other tests, `backend/tests/conftest.py`, `backend/Dockerfile`, `frontend/`, `README.md`, `AGENTS.md`, `.vscode/tasks.json` or anything under `agent/` except your report.

## Settings
- runMinutes: 9
- reason: the dispatch skill requires the coder to run in the foreground, and the supervisor's tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order. Other containers of this project may already be running; leave them as they are and do not run `docker compose down`.

- `docker compose build backend`: exit code 0.
- `docker compose run --rm backend pytest -q`: exit code 0, and the last line of output starts with `91 passed`. (Before this task it reports 83 passed.) The run takes between one and two minutes; wait for it and do not start it twice.
- `docker compose run --rm backend python -c "import app.worker, app.processing; print(sorted(app.processing.HANDLERS))"`: prints `['process_video']`.
