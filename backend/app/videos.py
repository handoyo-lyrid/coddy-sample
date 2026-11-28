import re
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_session
from app.models import Video
from app.schemas import VideoCreate, UploadStarted, video_to_out
from app.storage import get_s3_client

MAX_PARTS = 10000

router = APIRouter(prefix="/api/videos")


def part_count(size_bytes: int, part_size: int) -> int:
    return (size_bytes + part_size - 1) // part_size


def expected_part_length(size_bytes: int, part_size: int, part_number: int) -> int:
    if part_number == part_count(size_bytes, part_size):
        return size_bytes - part_size * (part_number - 1)
    return part_size


def display_name(filename: str) -> str:
    return filename.replace("\\", "/").rsplit("/", 1)[-1].strip()


def original_key(video_id: uuid.UUID, filename: str) -> str:
    extension = ""
    if "." in filename:
        extension = filename.rsplit(".", 1)[1].lower()
    if re.fullmatch(r"[a-z0-9]{1,8}", extension):
        return f"originals/{video_id}/original.{extension}"
    return f"originals/{video_id}/original"


def get_video_or_404(session: Session, video_id: uuid.UUID) -> Video:
    video = session.get(Video, video_id)
    if video is None:
        raise HTTPException(status_code=404, detail="video not found")
    return video


@router.post("", status_code=201)
def create_video(body: VideoCreate, session: Session = Depends(get_session)) -> UploadStarted:
    filename = display_name(body.filename)
    if not filename:
        raise HTTPException(status_code=422, detail="filename is empty")
    part_size = get_settings().upload_part_size_bytes
    count = part_count(body.size_bytes, part_size)
    if count > MAX_PARTS:
        raise HTTPException(status_code=413, detail="file is too large")
    video_id = uuid.uuid4()
    key = original_key(video_id, filename)
    result = get_s3_client().create_multipart_upload(
        Bucket=get_settings().s3_bucket,
        Key=key,
        ContentType=body.content_type or "application/octet-stream",
    )
    video = Video(
        id=video_id,
        filename=filename,
        content_type=body.content_type,
        size_bytes=body.size_bytes,
        original_key=key,
        upload_id=result["UploadId"],
        part_size=part_size,
    )
    session.add(video)
    session.commit()
    return UploadStarted(video=video_to_out(video), part_size=part_size, part_count=count)
