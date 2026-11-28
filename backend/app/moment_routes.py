"""The routes for candidate moments: list a video's moments, start its analysis, and save what a person
decides about each moment (adjust, dismiss, restore, accept).

Accepting a moment creates a clip exactly as `POST /api/clips` does; nothing is exported before a
person accepts (the owner's rule: the app suggests, a person decides).
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import jobqueue
from app.clips import checked_range, new_clip
from app.db import get_session
from app.models import Moment, Video
from app.schemas import (
    AcceptedMoment,
    MomentAccept,
    MomentOut,
    MomentUpdate,
    VideoMoments,
    VideoOut,
    clip_to_out,
    moment_to_out,
    video_to_out,
)

router = APIRouter(prefix="/api")


def get_video_or_404(session: Session, video_id: uuid.UUID) -> Video:
    """Return the video with this id.

    Raises HTTPException 404 when there is none.
    """
    video = session.get(Video, video_id)
    if video is None:
        raise HTTPException(status_code=404, detail="video not found")
    return video


def get_open_moment_or_error(session: Session, moment_id: uuid.UUID) -> Moment:
    """Return the moment with this id, unless it is already accepted.

    An accepted moment's clip exists, so its decision is final: it cannot be adjusted, dismissed or
    accepted again.
    Raises HTTPException 404 when there is no moment with this id.
    Raises HTTPException 409 when the moment is already accepted.
    """
    moment = session.get(Moment, moment_id)
    if moment is None:
        raise HTTPException(status_code=404, detail="moment not found")
    if moment.status == "accepted":
        raise HTTPException(status_code=409, detail="moment is already accepted")
    return moment


@router.get("/videos/{video_id}/moments")
def list_moments(video_id: uuid.UUID, session: Session = Depends(get_session)) -> VideoMoments:
    """Return a video's moments, best first, and the state of its analysis.

    Dismissed moments are included; the page shows what a person decides.
    Raises HTTPException 404 when the video is unknown.
    """
    video = get_video_or_404(session, video_id)
    moments = session.scalars(
        select(Moment).where(Moment.video_id == video_id).order_by(Moment.rank)
    ).all()
    return VideoMoments(
        analysis_status=video.analysis_status,
        analysis_error=video.analysis_error,
        items=[moment_to_out(moment) for moment in moments],
    )


@router.post("/videos/{video_id}/analysis", status_code=202)
def start_analysis(video_id: uuid.UUID, session: Session = Depends(get_session)) -> VideoOut:
    """Queue an analysis of a ready video and return the video as it is now.

    An analysed video is not analysed again, so that a person's decisions about the moments are never
    replaced.
    Raises HTTPException 404 when the video is unknown.
    Raises HTTPException 409 when the video is not ready, when its analysis is already queued, or
    when its analysis is already done.
    """
    video = get_video_or_404(session, video_id)
    if video.status != "ready":
        raise HTTPException(status_code=409, detail="video is not ready")
    if video.analysis_status == "queued":
        raise HTTPException(status_code=409, detail="analysis is already queued")
    if video.analysis_status == "done":
        raise HTTPException(status_code=409, detail="video is already analysed")
    video.analysis_status = "queued"
    video.analysis_error = None
    jobqueue.enqueue(session, "analyse_video", {"video_id": str(video.id)})
    session.commit()
    return video_to_out(video)


@router.patch("/moments/{moment_id}")
def update_moment(moment_id: uuid.UUID, body: MomentUpdate, session: Session = Depends(get_session)) -> MomentOut:
    """Save what a person decided about a moment: an adjusted range, or a dismissal or its undo.

    A field left out keeps its value; the suggestion never changes.
    Raises HTTPException 404 when the moment is unknown.
    Raises HTTPException 409 when the moment is already accepted.
    Raises HTTPException 422 when a replaced range does not fit the video.
    """
    moment = get_open_moment_or_error(session, moment_id)
    if body.start_seconds is not None or body.end_seconds is not None:
        video = session.get(Video, moment.video_id)
        start = body.start_seconds if body.start_seconds is not None else moment.start_seconds
        end = body.end_seconds if body.end_seconds is not None else moment.end_seconds
        moment.start_seconds, moment.end_seconds = checked_range(video, start, end)
    if body.status is not None:
        moment.status = body.status
    session.commit()
    return moment_to_out(moment)


@router.post("/moments/{moment_id}/accept", status_code=201)
def accept_moment(moment_id: uuid.UUID, body: MomentAccept, session: Session = Depends(get_session)) -> AcceptedMoment:
    """Accept a moment: create its clip exactly as `POST /api/clips` does and queue its export.

    A dismissed moment can be accepted too; a caller gets the moment as it is now and the clip that
    was created. Nothing is exported before this: the person decides.
    Raises HTTPException 404 when the moment is unknown.
    Raises HTTPException 409 when the moment is already accepted, or when the video is not ready.
    Raises HTTPException 422 when the name is empty once trimmed or the range does not fit the video.
    """
    moment = get_open_moment_or_error(session, moment_id)
    video = session.get(Video, moment.video_id)
    start = body.start_seconds if body.start_seconds is not None else moment.start_seconds
    end = body.end_seconds if body.end_seconds is not None else moment.end_seconds
    clip = new_clip(session, video, body.name, start, end)
    moment.start_seconds = clip.start_seconds
    moment.end_seconds = clip.end_seconds
    moment.status = "accepted"
    moment.clip_id = clip.id
    session.commit()
    return AcceptedMoment(moment=moment_to_out(moment), clip=clip_to_out(clip))
