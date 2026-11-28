"""The upload and library routes of the videos API, under /api/videos.

A file arrives in parts, and each part goes straight into a multipart upload of the object storage, so the
backend never holds more than one part in memory.
"""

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

# The object storage accepts at most 10000 parts per upload.
# With parts of 16 MiB that allows files of about 156 GiB.
MAX_PARTS = 10000

router = APIRouter(prefix="/api/videos")


def part_count(size_bytes: int, part_size: int) -> int:
    """Return how many parts a file of size_bytes has when it is cut into pieces of part_size.

    The last part may be shorter.
    """
    return (size_bytes + part_size - 1) // part_size


def expected_part_length(size_bytes: int, part_size: int, part_number: int) -> int:
    """Return how many bytes the part with this number must have.

    part_size for every part except the last, and what is left for the last.
    """
    if part_number == part_count(size_bytes, part_size):
        return size_bytes - part_size * (part_number - 1)
    return part_size


def display_name(filename: str) -> str:
    """Return the file name without any folder in front of it and without spaces around it.

    Some browsers send a whole path.
    """
    return filename.replace("\\", "/").rsplit("/", 1)[-1].strip()


def original_key(video_id: uuid.UUID, filename: str) -> str:
    """Return the object key for a video's original: originals/{id}/original.{extension}.

    The extension is kept, in lower case, only when it is one to eight letters or digits; otherwise the key
    has no extension. That way nothing a person typed into a file name can end up as an odd object key.
    """
    extension = ""
    if "." in filename:
        extension = filename.rsplit(".", 1)[1].lower()
    if re.fullmatch(r"[a-z0-9]{1,8}", extension):
        return f"originals/{video_id}/original.{extension}"
    return f"originals/{video_id}/original"


def get_video_or_404(session: Session, video_id: uuid.UUID) -> Video:
    """Return the video with this id.

    Raises HTTPException 404 when there is none.
    """
    video = session.get(Video, video_id)
    if video is None:
        raise HTTPException(status_code=404, detail="video not found")
    return video


@router.post("", status_code=201)
def create_video(body: VideoCreate, session: Session = Depends(get_session)) -> UploadStarted:
    """Start an upload.

    Creates a multipart upload in the object storage and a video row with the status "uploading", and answers
    201 with the video, the part size and the number of parts to send.
    Raises HTTPException 422 when the file name is empty once its folder is removed.
    Raises HTTPException 413 when the file would need more than MAX_PARTS parts.
    """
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
    """Check one part and store it in the object storage.

    This runs in a worker thread, so it opens a database session of its own instead of sharing one with the
    request.
    Raises HTTPException 404 for an unknown video.
    Raises HTTPException 409 when the upload is already finished.
    Raises HTTPException 400 when the part number is out of range or the body does not have exactly the
    expected length.
    """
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
    """Receive one part of an upload and answer 204.

    This is the only async route, because the body has to be awaited. The size is checked from the
    Content-Length header before the body is read, so a part that is too large is refused without being
    taken into memory; the storing itself blocks and therefore runs in a thread.
    Raises HTTPException 411 without a Content-Length.
    Raises HTTPException 413 when the Content-Length is larger than the part size.
    Raises whatever store_part raises.
    """
    declared = request.headers.get("content-length", "")
    if not declared.isdigit():
        raise HTTPException(status_code=411, detail="Content-Length is required")
    if int(declared) > get_settings().upload_part_size_bytes:
        raise HTTPException(status_code=413, detail="part is larger than the part size")
    body = await request.body()
    await run_in_threadpool(store_part, video_id, part_number, body)
    return Response(status_code=204)


def stored_parts(video: Video) -> dict[int, tuple[int, str]]:
    """Ask the object storage which parts of this upload it has.

    Returns them as part number to (size in bytes, ETag).
    """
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
    """Finish an upload.

    Checks that every part is stored with the right size, completes the multipart upload, sets the video to
    "processing" and queues its process_video job in the same transaction. Answers with the video.
    Raises HTTPException 404 for an unknown video.
    Raises HTTPException 409 when the upload is already finished.
    Raises HTTPException 409 with the detail {"message": "upload is incomplete", "missing_parts": [...]} when
    parts are missing or have the wrong size.
    """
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
    """Cancel an unfinished upload: abort the multipart upload and delete the video row, then answer 204.

    It does not matter if the storage no longer knows the upload. Only a video that is still "uploading" can
    be cancelled, because a finished original is never deleted.
    Raises HTTPException 404 for an unknown video.
    Raises HTTPException 409 when the upload is already finished.
    """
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
    """Return one page of the library, newest first, and the number of videos in the whole library.

    limit is 1 to 200 (default 50), offset is how many videos to skip.
    """
    total = session.scalar(select(func.count()).select_from(Video))
    videos = session.scalars(
        select(Video).order_by(Video.created_at.desc(), Video.id.asc()).limit(limit).offset(offset)
    ).all()
    return VideoList(items=[video_to_out(video) for video in videos], total=total)


@router.get("/{video_id}")
def get_video(video_id: uuid.UUID, session: Session = Depends(get_session)) -> VideoOut:
    """Return one video.

    Raises HTTPException 404 when there is none with this id.
    """
    return video_to_out(get_video_or_404(session, video_id))
