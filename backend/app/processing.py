"""Job handlers: turn an uploaded video into a library entry, and export a clip a person asked for."""

import tempfile
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.config import get_settings
from app.media import make_clip, make_preview, make_thumbnail, probe
from app.models import Clip, Video
from app.storage import get_s3_client

PRESIGN_SECONDS = 6 * 3600
MAX_VIDEO_ERROR_LENGTH = 500
MAX_CLIP_ERROR_LENGTH = 500


def original_url(video: Video) -> str:
    """Presigned URL for the video's original, valid for PRESIGN_SECONDS seconds."""
    bucket = get_settings().s3_bucket
    return get_s3_client().generate_presigned_url(
        "get_object",
        Params={"Bucket": bucket, "Key": video.original_key},
        ExpiresIn=PRESIGN_SECONDS,
    )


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


HANDLERS: dict[str, Callable[[Session, dict[str, Any]], None]] = {
    "process_video": process_video,
    "export_clip": export_clip,
}
FAILURE_HANDLERS: dict[str, Callable[[Session, dict[str, Any], str], None]] = {
    "process_video": process_video_failed,
    "export_clip": export_clip_failed,
}
