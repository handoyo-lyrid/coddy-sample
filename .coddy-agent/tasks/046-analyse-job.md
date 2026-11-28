# 046: The analysis job, queued after processing

## Goal
After a video is processed, the worker analyses it: it reads the scene changes, the sound levels and the speech of the video's preview, turns them into ranked candidate moments, and stores the moments and the transcript. This task adds the job handler `analyse_video` and its failure handler to `backend/app/processing.py`, makes `process_video` queue the analysis, adapts two existing test files to that, and adds the tests the job is measured by.

## Context
- Everything the handler needs exists: `read_scene_changes`, `extract_sound`, `read_sound_windows` and `SoundWindow` in `backend/app/signals.py`; `Transcript`, `model_available` and `transcribe_sound` in `backend/app/speech.py`; `find_events` and `build_candidates` in `backend/app/moments.py` (a `Candidate` has `start_seconds`, `end_seconds`, `score`, `reason` and `events`, a tuple of `Event` dataclasses); the models `Moment` and `TranscriptSegment` and the video columns `analysis_status`, `analysis_error` and `transcript_language` in `backend/app/models.py`; `jobqueue.enqueue` in `backend/app/jobqueue.py`; the settings `transcribe_model_dir` and `transcribe_threads` in `backend/app/config.py`.
- How the worker treats a handler (`backend/app/worker.py`, unchanged): a handler that returns has succeeded. `MediaError` means "this file cannot be used": the job fails at once and the failure handler runs. Any other exception is retried up to the job's `max_attempts` (3), and the failure handler runs after the last one. Each video has its own job, so one video's failure never stops another's analysis.
- Why the preview and not the original: the same timeline, already upright and in standard colour, at most 1280 pixels and 30 frames per second, so it decodes several times faster (decision 28 in `.coddy-agent/DECISIONS.md`). Why the analysis is queued in the same transaction as the video becomes ready: then a ready video always has its analysis coming, and a failed commit leaves neither (decision 31).
- After this change, processing a video leaves one more job in the queue. Two existing tests assumed that nothing is left: `backend/tests/test_processing.py` asserts the list of jobs, and the helper `ready_video` in `backend/tests/test_clip_export.py` expects the export to be the next job. Both are adapted below, exactly as given; no other existing test changes.

## Files

### Change `backend/app/processing.py`
Seven changes. Nothing else in the file changes.

1. Replace the module docstring (the first line) with exactly:

```python
"""Job handlers: turn an uploaded video into a library entry, find its candidate moments, and export a
clip a person asked for."""
```

2. Replace the import block (from `import tempfile` down to `from app.storage import get_s3_client`) with exactly:

```python
import dataclasses
import logging
import tempfile
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app import jobqueue
from app.config import get_settings
from app.media import MediaError, make_clip, make_preview, make_thumbnail, probe
from app.models import Clip, Moment, TranscriptSegment, Video
from app.moments import build_candidates, find_events
from app.signals import SoundWindow, extract_sound, read_scene_changes, read_sound_windows
from app.speech import Transcript, model_available, transcribe_sound
from app.storage import get_s3_client
```

3. After the line `MAX_CLIP_ERROR_LENGTH = 500` add exactly:

```python
MAX_ANALYSIS_ERROR_LENGTH = 500
# ffmpeg may take this many seconds per second of video while the analysis reads it, and never less
# than ANALYSIS_MIN_TIMEOUT_SECONDS in all, before it counts as stuck.
ANALYSIS_SECONDS_PER_SECOND = 20
ANALYSIS_MIN_TIMEOUT_SECONDS = 600.0

logger = logging.getLogger("moments.processing")
```

4. Replace the function `original_url` with these two functions, exactly:

```python
def presigned_url(key: str) -> str:
    """Presigned URL for the object with this key in the bucket, valid for PRESIGN_SECONDS seconds."""
    return get_s3_client().generate_presigned_url(
        "get_object",
        Params={"Bucket": get_settings().s3_bucket, "Key": key},
        ExpiresIn=PRESIGN_SECONDS,
    )


def original_url(video: Video) -> str:
    """Presigned URL for the video's original, valid for PRESIGN_SECONDS seconds."""
    return presigned_url(video.original_key)
```

5. In `process_video`, the last three lines are `video.status = "ready"`, `video.error = None` and `session.commit()`. Between `video.error = None` and `session.commit()` add these four lines (indented four spaces):

```python
    # The analysis is queued in the same transaction, so a ready video always has its analysis
    # coming, and a failed commit leaves neither.
    video.analysis_status = "queued"
    jobqueue.enqueue(session, "analyse_video", {"video_id": str(video.id)})
```

6. After the function `export_clip_failed` and before `HANDLERS`, add two functions, separated as usual by two empty lines.

`analyse_video(session: Session, payload: dict[str, Any]) -> None`, with exactly this docstring:

```python
    """Find the candidate moments of the video named in the payload, and store them and its transcript.

    It reads the video's preview, not the original: the same timeline, already upright and in
    standard colour, and much cheaper to decode (decision 28). The scene changes are always read; the
    sound levels only when the video has sound, and the speech only when it has sound and the speech
    model is there. In one transaction it then removes the video's earlier suggested moments and its
    transcript, stores the new ones and marks the analysis done. A job for a video that no longer
    exists does nothing.
    Raises MediaError when the video has no preview, so that the job is not retried. Raises whatever
    the signal readers raise; the worker decides what that means.
    """
```

and these steps:
  1. `video = session.get(Video, uuid.UUID(payload["video_id"]))`; return when it is `None`.
  2. When `video.preview_key is None or video.duration_seconds is None`, raise `MediaError("the video has no preview to analyse")`.
  3. `settings = get_settings()`, `source = presigned_url(video.preview_key)`, `duration = video.duration_seconds`, `timeout = max(ANALYSIS_MIN_TIMEOUT_SECONDS, duration * ANALYSIS_SECONDS_PER_SECOND)`.
  4. `changes = read_scene_changes(source, timeout)`; `windows: list[SoundWindow] = []`; `transcript = Transcript(language=None, segments=[])`.
  5. Only when `video.has_audio` is true: in a `tempfile.TemporaryDirectory()`, let `sound` be the path `sound.raw` in it; `extract_sound(source, sound, timeout)`; `windows = read_sound_windows(sound)`; then, if `model_available(settings.transcribe_model_dir)`, `transcript = transcribe_sound(sound, settings.transcribe_model_dir, settings.transcribe_threads)`, otherwise log a warning with `logger.warning("no speech model in %s: analysing video %s without speech", settings.transcribe_model_dir, video.id)`.
  6. `candidates = build_candidates(find_events(windows, changes, transcript.segments, duration), duration)`.
  7. Delete the video's moments whose status is `"suggested"` and all its transcript segments, with `session.execute(delete(Moment).where(Moment.video_id == video.id, Moment.status == "suggested"))` and `session.execute(delete(TranscriptSegment).where(TranscriptSegment.video_id == video.id))`. (Put a blank line before this step: it starts the writing half of the function.)
  8. For each candidate, numbered from 1 in the order `build_candidates` returned them (`enumerate(candidates, start=1)`), `session.add` a `Moment` with `video_id=video.id`, `rank=<the number>`, `score`, `reason`, `signals=[dataclasses.asdict(event) for event in candidate.events]`, and both `suggested_start_seconds` and `start_seconds` set to `candidate.start_seconds`, both `suggested_end_seconds` and `end_seconds` set to `candidate.end_seconds`.
  9. For each segment of `transcript.segments`, `session.add` a `TranscriptSegment` with `video_id=video.id`, its `start_seconds`, its `end_seconds` and `content=segment.text`.
  10. `video.analysis_status = "done"`, `video.analysis_error = None`, `video.transcript_language = transcript.language`, then `session.commit()`.

`analyse_video_failed(session: Session, payload: dict[str, Any], message: str) -> None`, with exactly this docstring:

```python
    """Mark the video's analysis failed, keeping the first MAX_ANALYSIS_ERROR_LENGTH characters of the reason.

    The video itself stays ready: it can still be played and cut by hand.
    """
```

It gets the video like `analyse_video` does and returns when there is none; otherwise it sets `video.analysis_status = "failed"` and `video.analysis_error = message[:MAX_ANALYSIS_ERROR_LENGTH]` and commits. It does not change `video.status`.

7. Register both: add the entry `"analyse_video": analyse_video,` as the last entry of `HANDLERS`, and `"analyse_video": analyse_video_failed,` as the last entry of `FAILURE_HANDLERS`.

### Change `backend/tests/test_processing.py`
In `test_an_uploaded_clip_appears_in_the_library_with_duration_thumbnail_and_preview`, replace these two lines:

```python
    assert [(job.kind, job.status, job.attempts) for job in jobs()] == [("process_video", "succeeded", 1)]
    assert worker.run_once(session, "test-worker") is False
```

with exactly:

```python
    assert [(job.kind, job.status, job.attempts) for job in jobs()] == [
        ("process_video", "succeeded", 1),
        ("analyse_video", "queued", 0),
    ]
    assert row(video_id).analysis_status == "queued"
```

Nothing else in the file changes.

### Change `backend/tests/test_clip_export.py`
Two changes in the helper `ready_video`, nothing else in the file.

1. Its docstring becomes exactly:

```python
    """Upload the bytes through the API, let the worker process them, and return the video's id.

    The analysis that processing queues is taken out of the queue again.
    """
```

2. Between its last `assert` line (the one that checks the status is `"ready"`) and `return video_id`, add exactly these three lines:

```python
    # These tests are about exports: without the analysis job, the export is the next job the worker takes.
    with get_engine().begin() as connection:
        connection.execute(sqlalchemy.text("DELETE FROM jobs WHERE kind = 'analyse_video'"))
```

`get_engine` and `sqlalchemy` are already imported in that file.

### Create `backend/tests/test_analysis.py`
Exactly this content:

```python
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
```

## Constraints
- Python 3.13. No new dependencies.
- Do not create or change any file other than the four named above and your report. In particular do not change `backend/app/worker.py`, `backend/app/moments.py`, `backend/app/signals.py` or `backend/app/speech.py`.
- The files and lines this spec gives contain a few lines longer than 110 characters. Keep them as given.

## Settings
- runMinutes: 9
- reason: this machine has no dispatcher, so the supervisor starts the coder in the foreground, and its tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order.

- `docker compose build backend`: exit code 0.
- `docker compose run --rm backend pytest -q tests/test_analysis.py tests/test_processing.py tests/test_clip_export.py tests/test_documentation.py`: exit code 0, and the last line of the output contains `41 passed`. It takes about two minutes. (Before this task `tests/test_analysis.py` does not exist.)
