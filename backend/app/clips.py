"""The routes for clips under /api/clips.

Creating a clip only records what the person asked for and queues the export; the worker makes the
file. The original video is only read.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import jobqueue
from app.db import get_session
from app.models import Clip, Video
from app.schemas import ClipCreate, ClipList, ClipOut, clip_to_out

# The shortest clip that can be made, in seconds.
MIN_CLIP_SECONDS = 0.5

router = APIRouter(prefix="/api/clips")


def get_clip_or_404(session: Session, clip_id: uuid.UUID) -> Clip:
    """Return the clip with this id.

    Raises HTTPException 404 when there is none.
    """
    clip = session.get(Clip, clip_id)
    if clip is None:
        raise HTTPException(status_code=404, detail="clip not found")
    return clip


@router.post("", status_code=201)
def create_clip(body: ClipCreate, session: Session = Depends(get_session)) -> ClipOut:
    """Create a clip and queue its export.

    Records only what the person asked for; the worker makes the file. An end past the end of the
    video is moved to the end, because the preview may be a frame longer than the original.
    Raises HTTPException 404 when the video is unknown.
    Raises HTTPException 409 when the video is not ready.
    Raises HTTPException 422 when the name is empty once trimmed, when the start lies at or past the
    end of the video, or when the clip would be shorter than MIN_CLIP_SECONDS.
    """
    video = session.get(Video, body.video_id)
    if video is None:
        raise HTTPException(status_code=404, detail="video not found")
    if video.status != "ready" or video.duration_seconds is None:
        raise HTTPException(status_code=409, detail="video is not ready")
    name = body.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="name is empty")
    if body.start_seconds >= video.duration_seconds:
        raise HTTPException(status_code=422, detail="start is past the end of the video")
    end_seconds = min(body.end_seconds, video.duration_seconds)
    if end_seconds - body.start_seconds < MIN_CLIP_SECONDS:
        raise HTTPException(
            status_code=422, detail=f"a clip must be at least {MIN_CLIP_SECONDS} seconds long"
        )
    clip = Clip(
        id=uuid.uuid4(),
        video_id=video.id,
        name=name,
        start_seconds=body.start_seconds,
        end_seconds=end_seconds,
    )
    session.add(clip)
    jobqueue.enqueue(session, "export_clip", {"clip_id": str(clip.id)})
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
