import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models import Video


class VideoCreate(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    size_bytes: int = Field(ge=1)
    content_type: str | None = Field(default=None, max_length=255)


class VideoOut(BaseModel):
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


class VideoList(BaseModel):
    items: list[VideoOut]
    total: int


class UploadStarted(BaseModel):
    video: VideoOut
    part_size: int
    part_count: int


def video_to_out(video: Video) -> VideoOut:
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
    )
