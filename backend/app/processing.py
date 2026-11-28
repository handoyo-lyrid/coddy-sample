"""Job handlers that turn an uploaded video into a library entry."""

import tempfile
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.config import get_settings
from app.media import make_preview, make_thumbnail, probe
from app.models import Video
from app.storage import get_s3_client

PRESIGN_SECONDS = 6 * 3600
MAX_VIDEO_ERROR_LENGTH = 500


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


HANDLERS: dict[str, Callable[[Session, dict[str, Any]], None]] = {
    "process_video": process_video,
}
FAILURE_HANDLERS: dict[str, Callable[[Session, dict[str, Any], str], None]] = {
    "process_video": process_video_failed,
}
