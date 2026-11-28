"""The routes for clips under /api/clips.

Creating a clip only records what the person asked for and queues the export; the worker makes the
file. The original video is only read.
"""

import uuid
from urllib.parse import quote

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import jobqueue
from app.db import get_session
from app.delivery import stream_object
from app.models import Clip, Video
from app.schemas import ClipCreate, ClipList, ClipOut, clip_to_out

# The shortest clip that can be made, in seconds.
MIN_CLIP_SECONDS = 0.5
# The longest name a download may have, in characters, before the ".mp4" suffix is added.
MAX_FILE_NAME_LENGTH = 100
# The characters Windows, macOS and Linux refuse in a file name.
FORBIDDEN_IN_FILE_NAMES = '\\/:*?"<>|'

router = APIRouter(prefix="/api/clips")


def get_clip_or_404(session: Session, clip_id: uuid.UUID) -> Clip:
    """Return the clip with this id.

    Raises HTTPException 404 when there is none.
    """
    clip = session.get(Clip, clip_id)
    if clip is None:
        raise HTTPException(status_code=404, detail="clip not found")
    return clip


def checked_range(video: Video, start_seconds: float, end_seconds: float) -> tuple[float, float]:
    """Return the range of a clip of the video, with an end past the end of the video moved to the end.

    The end is moved because a person marks positions on the preview, which may be a frame longer
    than the original.
    Raises HTTPException 422 when the start lies at or past the end of the video, or when the range
    would be shorter than MIN_CLIP_SECONDS.
    """
    if start_seconds >= video.duration_seconds:
        raise HTTPException(status_code=422, detail="start is past the end of the video")
    end_seconds = min(end_seconds, video.duration_seconds)
    if end_seconds - start_seconds < MIN_CLIP_SECONDS:
        raise HTTPException(
            status_code=422, detail=f"a clip must be at least {MIN_CLIP_SECONDS} seconds long"
        )
    return start_seconds, end_seconds


def new_clip(session: Session, video: Video, name: str, start_seconds: float, end_seconds: float) -> Clip:
    """Add a clip of the video to the session and queue its export, without committing.

    Records only what the person asked for; the worker makes the file. The name is trimmed and the
    range goes through checked_range. The caller commits, so that the clip, its export job and any
    other change of the same request are stored together or not at all.
    Raises HTTPException 409 when the video is not ready.
    Raises HTTPException 422 when the name is empty once trimmed, and the errors of checked_range.
    """
    if video.status != "ready" or video.duration_seconds is None:
        raise HTTPException(status_code=409, detail="video is not ready")
    name = name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="name is empty")
    start_seconds, end_seconds = checked_range(video, start_seconds, end_seconds)
    clip = Clip(
        id=uuid.uuid4(),
        video_id=video.id,
        name=name,
        start_seconds=start_seconds,
        end_seconds=end_seconds,
    )
    session.add(clip)
    jobqueue.enqueue(session, "export_clip", {"clip_id": str(clip.id)})
    return clip


@router.post("", status_code=201)
def create_clip(body: ClipCreate, session: Session = Depends(get_session)) -> ClipOut:
    """Create a clip and queue its export.

    Raises HTTPException 404 when the video is unknown, and the errors of new_clip: 409 when the
    video is not ready, 422 for an empty name or a range that does not fit.
    """
    video = session.get(Video, body.video_id)
    if video is None:
        raise HTTPException(status_code=404, detail="video not found")
    clip = new_clip(session, video, body.name, body.start_seconds, body.end_seconds)
    session.commit()
    return clip_to_out(clip)


@router.get("")
def list_clips(
    video_id: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
) -> ClipList:
    """Return one page of clips, newest first, and the number of clips that match the request.

    When video_id is given, both the page and the total cover only the clips of that video; an
    unknown video id gives an empty page and a total of 0.
    """
    statement = select(Clip).order_by(Clip.created_at.desc(), Clip.id.asc())
    count_statement = select(func.count()).select_from(Clip)
    if video_id is not None:
        statement = statement.where(Clip.video_id == video_id)
        count_statement = count_statement.where(Clip.video_id == video_id)
    total = session.scalar(count_statement)
    clips = session.scalars(statement.limit(limit).offset(offset)).all()
    return ClipList(items=[clip_to_out(clip) for clip in clips], total=total)


@router.get("/{clip_id}")
def get_clip(clip_id: uuid.UUID, session: Session = Depends(get_session)) -> ClipOut:
    """Return one clip.

    Raises HTTPException 404 when there is none with this id.
    """
    return clip_to_out(get_clip_or_404(session, clip_id))


def ascii_file_name(name: str) -> str:
    """Return a file name every client can take, with the ".mp4" suffix added.

    A character stays only when it is an ASCII letter, digit, space, dash, underscore or dot;
    every other character becomes an underscore. The name is trimmed of spaces and dots at both
    ends and cut to MAX_FILE_NAME_LENGTH characters. A name that is left with nothing uses "clip".
    """
    ascii_name = "".join(
        ch if ch.isascii() and (ch.isalnum() or ch in " -_.") else "_" for ch in name
    )
    ascii_name = ascii_name.strip(" .")
    if not ascii_name:
        ascii_name = "clip"
    return ascii_name[:MAX_FILE_NAME_LENGTH] + ".mp4"


def utf8_file_name(name: str) -> str:
    """Return a file name percent-encoded for clients that understand UTF-8, with the ".mp4" suffix added.

    A character stays only when it is printable and is not in FORBIDDEN_IN_FILE_NAMES; every other
    character is dropped. The name is trimmed of spaces and dots at both ends and cut to
    MAX_FILE_NAME_LENGTH characters. A name that is left with nothing uses "clip".
    """
    utf8_name = "".join(
        ch for ch in name if ch.isprintable() and ch not in FORBIDDEN_IN_FILE_NAMES
    )
    utf8_name = utf8_name.strip(" .")
    if not utf8_name:
        utf8_name = "clip"
    return quote(utf8_name[:MAX_FILE_NAME_LENGTH] + ".mp4", safe="")


@router.get("/{clip_id}/file")
def get_clip_file(
    clip_id: uuid.UUID,
    download: bool = Query(default=False),
    range_header: str | None = Header(default=None, alias="Range"),
    session: Session = Depends(get_session),
) -> StreamingResponse:
    """Stream the exported file of a ready clip, with byte-range support.

    With download=true the response is an attachment, and the file name is given twice in
    Content-Disposition: an ASCII filename="..." for clients that cannot carry non-ASCII names,
    and a percent-encoded filename*=UTF-8''... for every other client. Without it the response has
    no Content-Disposition header at all.

    Raises HTTPException 404 when the clip does not exist, when the clip is not ready, or when
    the file is missing in the storage.
    """
    clip = get_clip_or_404(session, clip_id)
    if clip.status != "ready" or not clip.export_key:
        raise HTTPException(status_code=404, detail="clip is not ready")
    response = stream_object(clip.export_key, "video/mp4", range_header)
    if download:
        ascii_name = ascii_file_name(clip.name)
        utf8_name = utf8_file_name(clip.name)
        response.headers["Content-Disposition"] = (
            f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{utf8_name}"
        )
    return response
