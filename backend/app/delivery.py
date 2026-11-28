"""Streams ready videos' thumbnails and previews, with byte-range support."""

import re
import uuid
from collections.abc import Iterator

from botocore.exceptions import ClientError
from botocore.response import StreamingBody
from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_session
from app.storage import get_s3_client
from app.videos import get_video_or_404

CHUNK_BYTES = 256 * 1024

router = APIRouter(prefix="/api/videos")


def parse_range(header: str | None, size: int) -> tuple[int, int] | None:
    """Parse a Range header into (start, end), both included, or None to send the whole file.

    Raises HTTPException 416 when the range cannot be served.
    """
    if header is None or header == "":
        return None
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", header.strip())
    if match is None:
        return None
    first, second = match.groups()
    if first == "" and second == "":
        return None
    if first == "":
        # Suffix range: the last n bytes.
        n = int(second)
        if n == 0 or size == 0:
            raise HTTPException(
                status_code=416,
                detail="range cannot be served",
                headers={"Content-Range": f"bytes */{size}"},
            )
        return (max(size - n, 0), size - 1)
    start = int(first)
    end = int(second) if second != "" else size - 1
    end = min(end, size - 1)
    if start >= size or start > end:
        raise HTTPException(
            status_code=416,
            detail="range cannot be served",
            headers={"Content-Range": f"bytes */{size}"},
        )
    return (start, end)


def chunks(body: StreamingBody) -> Iterator[bytes]:
    """Yield the object's bytes in chunks, closing the body when done."""
    try:
        yield from body.iter_chunks(CHUNK_BYTES)
    finally:
        body.close()


def stream_object(key: str, media_type: str, range_header: str | None) -> StreamingResponse:
    """Stream the object at key, honoring a Range header if it can be served.

    Raises HTTPException 404 when the object is missing; any other ClientError is raised again.
    """
    bucket = get_settings().s3_bucket
    client = get_s3_client()
    try:
        size = client.head_object(Bucket=bucket, Key=key)["ContentLength"]
    except ClientError as exc:
        if exc.response["Error"]["Code"] in ("404", "NoSuchKey"):
            raise HTTPException(status_code=404, detail="file not found") from exc
        raise

    headers = {"Accept-Ranges": "bytes", "Cache-Control": "private, max-age=3600"}
    byte_range = parse_range(range_header, size)

    if byte_range is None:
        body = client.get_object(Bucket=bucket, Key=key)["Body"]
        headers["Content-Length"] = str(size)
        return StreamingResponse(chunks(body), status_code=200, media_type=media_type, headers=headers)

    start, end = byte_range
    body = client.get_object(Bucket=bucket, Key=key, Range=f"bytes={start}-{end}")["Body"]
    headers["Content-Length"] = str(end - start + 1)
    headers["Content-Range"] = f"bytes {start}-{end}/{size}"
    return StreamingResponse(chunks(body), status_code=206, media_type=media_type, headers=headers)


@router.get("/{video_id}/thumbnail")
def get_thumbnail(
    video_id: uuid.UUID,
    range_header: str | None = Header(default=None, alias="Range"),
    session: Session = Depends(get_session),
) -> StreamingResponse:
    """Stream the thumbnail of a ready video, with byte-range support."""
    video = get_video_or_404(session, video_id)
    if video.status != "ready" or not video.thumbnail_key:
        raise HTTPException(status_code=404, detail="thumbnail is not ready")
    return stream_object(video.thumbnail_key, "image/jpeg", range_header)


@router.get("/{video_id}/preview")
def get_preview(
    video_id: uuid.UUID,
    range_header: str | None = Header(default=None, alias="Range"),
    session: Session = Depends(get_session),
) -> StreamingResponse:
    """Stream the preview of a ready video, with byte-range support."""
    video = get_video_or_404(session, video_id)
    if video.status != "ready" or not video.preview_key:
        raise HTTPException(status_code=404, detail="preview is not ready")
    return stream_object(video.preview_key, "video/mp4", range_header)
