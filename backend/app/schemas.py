"""The JSON shapes of the API for videos, clips and moments: request and response bodies."""
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.models import Clip, Moment, Video


class VideoCreate(BaseModel):
    """The body of `POST /api/videos`.

    The file's name, its size in bytes (at least 1), and its content type when the browser knows one.
    """
    filename: str = Field(min_length=1, max_length=255)
    size_bytes: int = Field(ge=1)
    content_type: str | None = Field(default=None, max_length=255)


class VideoOut(BaseModel):
    """A video as the API returns it.

    It carries what a client needs and no storage keys. The fields read from the file are null until
    the video has been processed; `width` and `height` are the picture as it is shown. `error` is only
    set for a failed video. `thumbnail_url` and `preview_url` are paths under `/api/videos/` and are
    only set for a ready video. `analysis_status` is null for a video that was never analysed, then
    `queued`, `done` or `failed`; `analysis_error` says why the analysis failed.
    """
    id: uuid.UUID
    filename: str
    status: str
    size_bytes: int
    duration_seconds: float | None
    width: int | None
    height: int | None
    recorded_at: datetime | None
    created_at: datetime
    error: str | None
    thumbnail_url: str | None
    preview_url: str | None
    analysis_status: str | None
    analysis_error: str | None


class VideoList(BaseModel):
    """One page of the library: the videos on it, and the number of videos in the whole library."""
    items: list[VideoOut]
    total: int


class UploadStarted(BaseModel):
    """The answer to `POST /api/videos`.

    The new video, the size of one part in bytes, and how many parts the client must send.
    """
    video: VideoOut
    part_size: int
    part_count: int


def video_to_out(video: Video) -> VideoOut:
    """Convert a database row into the shape the API returns.

    The two URLs are set only when the video is ready and the file exists, so a client never gets a
    link that would answer 404.
    """
    ready = video.status == "ready"
    return VideoOut(
        id=video.id,
        filename=video.filename,
        status=video.status,
        size_bytes=video.size_bytes,
        duration_seconds=video.duration_seconds,
        width=video.width,
        height=video.height,
        recorded_at=video.recorded_at,
        created_at=video.created_at,
        error=video.error,
        thumbnail_url=f"/api/videos/{video.id}/thumbnail" if ready and video.thumbnail_key else None,
        preview_url=f"/api/videos/{video.id}/preview" if ready and video.preview_key else None,
        analysis_status=video.analysis_status,
        analysis_error=video.analysis_error,
    )


class ClipCreate(BaseModel):
    """The body of `POST /api/clips`.

    The video to cut from, the name of the moment (1 to 200 characters), and where the clip starts and
    ends, in seconds from the beginning of the video.
    """

    video_id: uuid.UUID
    name: str = Field(min_length=1, max_length=200)
    start_seconds: float = Field(ge=0, allow_inf_nan=False)
    end_seconds: float = Field(gt=0, allow_inf_nan=False)


class ClipOut(BaseModel):
    """A clip as the API returns it.

    `duration_seconds`, `width`, `height` and `size_bytes` describe the exported file and are null until
    the clip is ready. `error` is only set for a failed clip. `file_url` is the path of the exported
    file under `/api/clips/` and is only set for a ready clip.
    """

    id: uuid.UUID
    video_id: uuid.UUID
    name: str
    start_seconds: float
    end_seconds: float
    status: str
    duration_seconds: float | None
    width: int | None
    height: int | None
    size_bytes: int | None
    error: str | None
    created_at: datetime
    file_url: str | None


class ClipList(BaseModel):
    """One page of clips: the clips on it, and the number of clips that match the request."""

    items: list[ClipOut]
    total: int


def clip_to_out(clip: Clip) -> ClipOut:
    """Convert a database row into the shape the API returns.

    The file URL is set only when the clip is ready and its file exists, so a client never gets a link
    that would answer 404.
    """
    ready = clip.status == "ready"
    return ClipOut(
        id=clip.id,
        video_id=clip.video_id,
        name=clip.name,
        start_seconds=clip.start_seconds,
        end_seconds=clip.end_seconds,
        status=clip.status,
        duration_seconds=clip.duration_seconds,
        width=clip.width,
        height=clip.height,
        size_bytes=clip.size_bytes,
        error=clip.error,
        created_at=clip.created_at,
        file_url=f"/api/clips/{clip.id}/file" if ready and clip.export_key else None,
    )


class SignalOut(BaseModel):
    """One event a moment was built from: its kind (`loud`, `crowd`, `speech` or `scene`), where it is
    in the video, its strength from 0 to 1, and the sentence it adds to the reason."""

    kind: str
    start_seconds: float
    end_seconds: float
    strength: float
    detail: str


class MomentOut(BaseModel):
    """A candidate moment as the API returns it.

    `rank` is 1 for the best moment of its video and `score` is from 0 to 1. `suggested_start_seconds`
    and `suggested_end_seconds` are what the analysis proposed; `start_seconds` and `end_seconds` are
    the range as the person adjusted it. `status` is `suggested`, `accepted` or `dismissed`, and
    `clip_id` is the clip made when it was accepted.
    """

    id: uuid.UUID
    video_id: uuid.UUID
    rank: int
    score: float
    reason: str
    signals: list[SignalOut]
    suggested_start_seconds: float
    suggested_end_seconds: float
    start_seconds: float
    end_seconds: float
    status: str
    clip_id: uuid.UUID | None
    updated_at: datetime


class VideoMoments(BaseModel):
    """The answer to `GET /api/videos/{id}/moments`: the state of the video's analysis and its moments,
    best first."""

    analysis_status: str | None
    analysis_error: str | None
    items: list[MomentOut]


class MomentUpdate(BaseModel):
    """The body of `PATCH /api/moments/{id}`. Every field may be left out, and then keeps its value.

    `start_seconds` and `end_seconds` adjust the range; `status` dismisses the moment or undoes that.
    """

    start_seconds: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    end_seconds: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    status: Literal["suggested", "dismissed"] | None = None


class MomentAccept(BaseModel):
    """The body of `POST /api/moments/{id}/accept`: the name of the clip (1 to 200 characters) and,
    optionally, a range that replaces the moment's own."""

    name: str = Field(min_length=1, max_length=200)
    start_seconds: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    end_seconds: float | None = Field(default=None, gt=0, allow_inf_nan=False)


class AcceptedMoment(BaseModel):
    """The answer to accepting a moment: the moment as it is now, and the clip that was created."""

    moment: MomentOut
    clip: ClipOut


def moment_to_out(moment: Moment) -> MomentOut:
    """Convert a database row into the shape the API returns."""
    return MomentOut(
        id=moment.id,
        video_id=moment.video_id,
        rank=moment.rank,
        score=moment.score,
        reason=moment.reason,
        signals=[SignalOut(**signal) for signal in moment.signals],
        suggested_start_seconds=moment.suggested_start_seconds,
        suggested_end_seconds=moment.suggested_end_seconds,
        start_seconds=moment.start_seconds,
        end_seconds=moment.end_seconds,
        status=moment.status,
        clip_id=moment.clip_id,
        updated_at=moment.updated_at,
    )


class SearchHit(BaseModel):
    """One piece of speech that matches a search: the video it is in and that video's file name, where
    it is said in seconds, and the words."""

    video_id: uuid.UUID
    filename: str
    start_seconds: float
    end_seconds: float
    text: str


class SearchResults(BaseModel):
    """The answer to `GET /api/search`: the best matches, and how many pieces of speech match in all."""

    items: list[SearchHit]
    total: int
