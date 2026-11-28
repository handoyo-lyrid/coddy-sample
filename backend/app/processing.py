"""Job handlers: turn an uploaded video into a library entry, find its candidate moments, and export a
clip a person asked for."""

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

PRESIGN_SECONDS = 6 * 3600
MAX_VIDEO_ERROR_LENGTH = 500
MAX_CLIP_ERROR_LENGTH = 500
MAX_ANALYSIS_ERROR_LENGTH = 500
# ffmpeg may take this many seconds per second of video while the analysis reads it, and never less
# than ANALYSIS_MIN_TIMEOUT_SECONDS in all, before it counts as stuck.
ANALYSIS_SECONDS_PER_SECOND = 20
ANALYSIS_MIN_TIMEOUT_SECONDS = 600.0

logger = logging.getLogger("moments.processing")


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


def process_video(session: Session, payload: dict[str, Any]) -> None:
    """Probe the original, build its thumbnail and preview, and mark it ready.

    Raises whatever the media calls raise; the worker decides what that means.
    """
    video = session.get(Video, uuid.UUID(payload["video_id"]))
    if video is None:
        return
    source = original_url(video)
    info = probe(source)
    bucket = get_settings().s3_bucket
    with tempfile.TemporaryDirectory() as folder:
        thumbnail_path = Path(folder) / "thumbnail.jpg"
        preview_path = Path(folder) / "preview.mp4"
        make_thumbnail(source, info, thumbnail_path)
        make_preview(source, info, preview_path)
        s3 = get_s3_client()
        s3.upload_file(
            str(thumbnail_path),
            bucket,
            f"thumbnails/{video.id}.jpg",
            ExtraArgs={"ContentType": "image/jpeg"},
        )
        s3.upload_file(
            str(preview_path),
            bucket,
            f"previews/{video.id}.mp4",
            ExtraArgs={"ContentType": "video/mp4"},
        )
    video.duration_seconds = info.duration_seconds
    video.width = info.width
    video.height = info.height
    video.rotation = info.rotation
    video.video_codec = info.video_codec
    video.has_audio = info.has_audio
    video.is_hdr = info.is_hdr
    video.recorded_at = info.recorded_at
    video.thumbnail_key = f"thumbnails/{video.id}.jpg"
    video.preview_key = f"previews/{video.id}.mp4"
    video.status = "ready"
    video.error = None
    # The analysis is queued in the same transaction, so a ready video always has its analysis
    # coming, and a failed commit leaves neither.
    video.analysis_status = "queued"
    jobqueue.enqueue(session, "analyse_video", {"video_id": str(video.id)})
    session.commit()


def process_video_failed(session: Session, payload: dict[str, Any], message: str) -> None:
    """Mark the video failed, keeping only the first MAX_VIDEO_ERROR_LENGTH characters."""
    video = session.get(Video, uuid.UUID(payload["video_id"]))
    if video is None:
        return
    video.status = "failed"
    video.error = message[:MAX_VIDEO_ERROR_LENGTH]
    session.commit()


def export_clip(session: Session, payload: dict[str, Any]) -> None:
    """Export the clip named in the payload from the video's original and mark it ready.

    The original is read through a presigned URL and never changed; the clip is a new object in the
    storage. The exported file is probed before it is stored, so the length, the picture size and
    the size in bytes saved on the clip are those of the file a person will download. A job for a
    clip that no longer exists does nothing. It raises whatever the media calls raise, and the
    worker decides what that means.
    """
    clip = session.get(Clip, uuid.UUID(payload["clip_id"]))
    if clip is None:
        return
    video = session.get(Video, clip.video_id)
    source = original_url(video)
    info = probe(source)
    key = f"clips/{clip.id}.mp4"
    with tempfile.TemporaryDirectory() as folder:
        output = Path(folder) / "clip.mp4"
        make_clip(source, info, clip.start_seconds, clip.end_seconds - clip.start_seconds, output)
        exported = probe(str(output))
        size_bytes = output.stat().st_size
        get_s3_client().upload_file(
            str(output), get_settings().s3_bucket, key, ExtraArgs={"ContentType": "video/mp4"}
        )
    clip.export_key = key
    clip.duration_seconds = exported.duration_seconds
    clip.width = exported.width
    clip.height = exported.height
    clip.size_bytes = size_bytes
    clip.status = "ready"
    clip.error = None
    session.commit()


def export_clip_failed(session: Session, payload: dict[str, Any], message: str) -> None:
    """Mark the clip failed, keeping only the first MAX_CLIP_ERROR_LENGTH characters of the reason."""
    clip = session.get(Clip, uuid.UUID(payload["clip_id"]))
    if clip is None:
        return
    clip.status = "failed"
    clip.error = message[:MAX_CLIP_ERROR_LENGTH]
    session.commit()


def analyse_video(session: Session, payload: dict[str, Any]) -> None:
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
    video = session.get(Video, uuid.UUID(payload["video_id"]))
    if video is None:
        return
    if video.preview_key is None or video.duration_seconds is None:
        raise MediaError("the video has no preview to analyse")
    settings = get_settings()
    source = presigned_url(video.preview_key)
    duration = video.duration_seconds
    timeout = max(ANALYSIS_MIN_TIMEOUT_SECONDS, duration * ANALYSIS_SECONDS_PER_SECOND)
    changes = read_scene_changes(source, timeout)
    windows: list[SoundWindow] = []
    transcript = Transcript(language=None, segments=[])
    if video.has_audio:
        with tempfile.TemporaryDirectory() as folder:
            sound = Path(folder) / "sound.raw"
            extract_sound(source, sound, timeout)
            windows = read_sound_windows(sound)
            if model_available(settings.transcribe_model_dir):
                transcript = transcribe_sound(sound, settings.transcribe_model_dir, settings.transcribe_threads)
            else:
                logger.warning("no speech model in %s: analysing video %s without speech", settings.transcribe_model_dir, video.id)
    candidates = build_candidates(find_events(windows, changes, transcript.segments, duration), duration)

    session.execute(delete(Moment).where(Moment.video_id == video.id, Moment.status == "suggested"))
    session.execute(delete(TranscriptSegment).where(TranscriptSegment.video_id == video.id))
    for rank, candidate in enumerate(candidates, start=1):
        session.add(
            Moment(
                video_id=video.id,
                rank=rank,
                score=candidate.score,
                reason=candidate.reason,
                signals=[dataclasses.asdict(event) for event in candidate.events],
                suggested_start_seconds=candidate.start_seconds,
                suggested_end_seconds=candidate.end_seconds,
                start_seconds=candidate.start_seconds,
                end_seconds=candidate.end_seconds,
            )
        )
    for segment in transcript.segments:
        session.add(
            TranscriptSegment(
                video_id=video.id,
                start_seconds=segment.start_seconds,
                end_seconds=segment.end_seconds,
                content=segment.text,
            )
        )
    video.analysis_status = "done"
    video.analysis_error = None
    video.transcript_language = transcript.language
    session.commit()


def analyse_video_failed(session: Session, payload: dict[str, Any], message: str) -> None:
    """Mark the video's analysis failed, keeping the first MAX_ANALYSIS_ERROR_LENGTH characters of the reason.

    The video itself stays ready: it can still be played and cut by hand.
    """
    video = session.get(Video, uuid.UUID(payload["video_id"]))
    if video is None:
        return
    video.analysis_status = "failed"
    video.analysis_error = message[:MAX_ANALYSIS_ERROR_LENGTH]
    session.commit()


HANDLERS: dict[str, Callable[[Session, dict[str, Any]], None]] = {
    "process_video": process_video,
    "export_clip": export_clip,
    "analyse_video": analyse_video,
}
FAILURE_HANDLERS: dict[str, Callable[[Session, dict[str, Any], str], None]] = {
    "process_video": process_video_failed,
    "export_clip": export_clip_failed,
    "analyse_video": analyse_video_failed,
}
