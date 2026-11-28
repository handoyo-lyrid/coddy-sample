import re
import uuid

from botocore.exceptions import ClientError
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import jobqueue
from app.config import get_settings
from app.db import get_session, get_session_factory
from app.models import Video
from app.schemas import VideoCreate, VideoList, VideoOut, UploadStarted, video_to_out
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


def store_part(video_id: uuid.UUID, part_number: int, body: bytes) -> None:
    with get_session_factory()() as session:
        video = get_video_or_404(session, video_id)
        if video.status != "uploading":
            raise HTTPException(status_code=409, detail="upload is already finished")
        if not 1 <= part_number <= part_count(video.size_bytes, video.part_size):
            raise HTTPException(status_code=400, detail="part number is out of range")
        expected = expected_part_length(video.size_bytes, video.part_size, part_number)
        if len(body) != expected:
            raise HTTPException(status_code=400, detail=f"part {part_number} must be exactly {expected} bytes")
        get_s3_client().upload_part(
            Bucket=get_settings().s3_bucket,
            Key=video.original_key,
            UploadId=video.upload_id,
            PartNumber=part_number,
            Body=body,
        )


@router.put("/{video_id}/parts/{part_number}", status_code=204)
async def put_part(video_id: uuid.UUID, part_number: int, request: Request) -> Response:
    declared = request.headers.get("content-length", "")
    if not declared.isdigit():
        raise HTTPException(status_code=411, detail="Content-Length is required")
    if int(declared) > get_settings().upload_part_size_bytes:
        raise HTTPException(status_code=413, detail="part is larger than the part size")
    body = await request.body()
    await run_in_threadpool(store_part, video_id, part_number, body)
    return Response(status_code=204)


def stored_parts(video: Video) -> dict[int, tuple[int, str]]:
    bucket = get_settings().s3_bucket
    stored: dict[int, tuple[int, str]] = {}
    pages = get_s3_client().get_paginator("list_parts").paginate(
        Bucket=bucket,
        Key=video.original_key,
        UploadId=video.upload_id,
    )
    for page in pages:
        for item in page.get("Parts", []):
            stored[item["PartNumber"]] = (item["Size"], item["ETag"])
    return stored


@router.post("/{video_id}/complete")
def complete_upload(video_id: uuid.UUID, session: Session = Depends(get_session)) -> VideoOut:
    video = get_video_or_404(session, video_id)
    if video.status != "uploading":
        raise HTTPException(status_code=409, detail="upload is already finished")
    stored = stored_parts(video)
    count = part_count(video.size_bytes, video.part_size)
    missing = [
        number
        for number in range(1, count + 1)
        if number not in stored
        or stored[number][0] != expected_part_length(video.size_bytes, video.part_size, number)
    ]
    if missing:
        raise HTTPException(status_code=409, detail={"message": "upload is incomplete", "missing_parts": missing})
    bucket = get_settings().s3_bucket
    get_s3_client().complete_multipart_upload(
        Bucket=bucket,
        Key=video.original_key,
        UploadId=video.upload_id,
        MultipartUpload={"Parts": [{"PartNumber": number, "ETag": stored[number][1]} for number in range(1, count + 1)]},
    )
    video.status = "processing"
    video.upload_id = None
    jobqueue.enqueue(session, "process_video", {"video_id": str(video.id)})
    session.commit()
    return video_to_out(video)


@router.delete("/{video_id}", status_code=204)
def cancel_upload(video_id: uuid.UUID, session: Session = Depends(get_session)) -> Response:
    video = get_video_or_404(session, video_id)
    if video.status != "uploading":
        raise HTTPException(status_code=409, detail="only an unfinished upload can be cancelled")
    try:
        get_s3_client().abort_multipart_upload(
            Bucket=get_settings().s3_bucket,
            Key=video.original_key,
            UploadId=video.upload_id,
        )
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "NoSuchUpload":
            raise
    session.delete(video)
    session.commit()
    return Response(status_code=204)


@router.get("")
def list_videos(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
) -> VideoList:
    total = session.scalar(select(func.count()).select_from(Video))
    videos = session.scalars(
        select(Video).order_by(Video.created_at.desc(), Video.id.asc()).limit(limit).offset(offset)
    ).all()
    return VideoList(items=[video_to_out(video) for video in videos], total=total)


@router.get("/{video_id}")
def get_video(video_id: uuid.UUID, session: Session = Depends(get_session)) -> VideoOut:
    return video_to_out(get_video_or_404(session, video_id))
