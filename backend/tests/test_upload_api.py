import hashlib
import os
import uuid
import pytest
import sqlalchemy
from botocore.exceptions import ClientError
from fastapi.testclient import TestClient

from app.config import get_settings
from app.db import get_session_factory
from app.main import app
from app.models import Job, Video
from app.storage import get_s3_client

MIB = 1024 * 1024
PART = 5 * MIB

pytestmark = pytest.mark.usefixtures("clean_library", "small_parts")

client = TestClient(app)


@pytest.fixture
def small_parts(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "upload_part_size_bytes", PART)


def start(size: int, filename: str = "IMG_0001.MOV") -> dict:
    response = client.post("/api/videos", json={"filename": filename, "size_bytes": size, "content_type": "video/quicktime"})
    assert response.status_code == 201, response.text
    return response.json()


def put_part(video_id: str, number: int, body: bytes) -> int:
    return client.put(f"/api/videos/{video_id}/parts/{number}", content=body).status_code


def load(video_id: str) -> Video | None:
    with get_session_factory()() as session:
        return session.get(Video, uuid.UUID(video_id))


def stored_sha256(key: str) -> tuple[int, str]:
    digest = hashlib.sha256()
    size = 0
    body = get_s3_client().get_object(Bucket=get_settings().s3_bucket, Key=key)["Body"]
    for chunk in body.iter_chunks(MIB):
        digest.update(chunk)
        size += len(chunk)
    return size, digest.hexdigest()


def test_create_starts_an_upload() -> None:
    started = start(12 * MIB)
    assert (started["part_size"], started["part_count"]) == (PART, 3)
    video = started["video"]
    assert video["filename"] == "IMG_0001.MOV"
    assert video["status"] == "uploading"
    assert video["size_bytes"] == 12 * MIB
    assert video["thumbnail_url"] is None and video["preview_url"] is None
    assert video["duration_seconds"] is None and video["error"] is None
    row = load(video["id"])
    assert row is not None
    assert row.original_key == f"originals/{video['id']}/original.mov"
    assert row.upload_id
    assert row.part_size == PART


def test_create_counts_parts_exactly() -> None:
    assert start(PART)["part_count"] == 1
    assert start(PART + 1)["part_count"] == 2
    assert start(1)["part_count"] == 1


def test_create_keeps_only_the_file_name() -> None:
    video = start(10, "C:\\Users\\me\\Videos\\clip.mp4")["video"]
    assert video["filename"] == "clip.mp4"
    assert load(video["id"]).original_key == f"originals/{video['id']}/original.mp4"
    video = start(10, "/home/me/clip.final cut!")["video"]
    assert video["filename"] == "clip.final cut!"
    assert load(video["id"]).original_key == f"originals/{video['id']}/original"


@pytest.mark.parametrize(
    "body",
    [
        {"filename": "a.mp4", "size_bytes": 0},
        {"filename": "", "size_bytes": 10},
        {"filename": "videos/", "size_bytes": 10},
        {"size_bytes": 10},
        {"filename": "a.mp4"},
    ],
)
def test_create_rejects_bad_input(body: dict) -> None:
    assert client.post("/api/videos", json=body).status_code == 422


def test_create_rejects_a_file_with_too_many_parts() -> None:
    response = client.post("/api/videos", json={"filename": "a.mp4", "size_bytes": PART * 10000 + 1})
    assert response.status_code == 413


def test_a_whole_upload_ends_in_the_object_store() -> None:
    data = os.urandom(12 * MIB)
    started = start(len(data))
    video_id = started["video"]["id"]
    for number in range(1, 4):
        assert put_part(video_id, number, data[(number - 1) * PART : number * PART]) == 204
    response = client.post(f"/api/videos/{video_id}/complete")
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "processing"
    row = load(video_id)
    assert row is not None and row.status == "processing" and row.upload_id is None
    assert stored_sha256(row.original_key) == (len(data), hashlib.sha256(data).hexdigest())
    with get_session_factory()() as session:
        jobs = session.execute(sqlalchemy.select(Job)).scalars().all()
    assert [(job.kind, job.payload, job.status) for job in jobs] == [("process_video", {"video_id": video_id}, "queued")]


def test_a_part_can_be_sent_again() -> None:
    started = start(100)
    video_id = started["video"]["id"]
    assert put_part(video_id, 1, b"a" * 100) == 204
    assert put_part(video_id, 1, b"b" * 100) == 204
    assert client.post(f"/api/videos/{video_id}/complete").status_code == 200
    body = get_s3_client().get_object(Bucket=get_settings().s3_bucket, Key=load(video_id).original_key)["Body"].read()
    assert body == b"b" * 100


def test_part_requests_are_checked() -> None:
    video_id = start(PART + 10)["video"]["id"]
    assert put_part(video_id, 1, b"x" * 10) == 400
    assert put_part(video_id, 2, b"x" * 11) == 400
    assert put_part(video_id, 0, b"x" * 10) == 400
    assert put_part(video_id, 3, b"x" * 10) == 400
    assert put_part(video_id, 1, b"x" * (PART + 1)) == 413
    assert put_part(str(uuid.uuid4()), 1, b"x") == 404
    assert put_part(video_id, 2, b"x" * 10) == 204


def test_complete_reports_missing_parts() -> None:
    video_id = start(12 * MIB)["video"]["id"]
    assert put_part(video_id, 1, os.urandom(PART)) == 204
    response = client.post(f"/api/videos/{video_id}/complete")
    assert response.status_code == 409
    assert response.json() == {"detail": {"message": "upload is incomplete", "missing_parts": [2, 3]}}
    assert load(video_id).status == "uploading"


def test_a_finished_upload_cannot_be_changed() -> None:
    video_id = start(5)["video"]["id"]
    assert put_part(video_id, 1, b"hello") == 204
    assert client.post(f"/api/videos/{video_id}/complete").status_code == 200
    assert client.post(f"/api/videos/{video_id}/complete").status_code == 409
    assert put_part(video_id, 1, b"hello") == 409
    assert client.delete(f"/api/videos/{video_id}").status_code == 409
    assert stored_sha256(load(video_id).original_key)[0] == 5


def test_cancel_removes_an_unfinished_upload() -> None:
    video_id = start(12 * MIB)["video"]["id"]
    key = load(video_id).original_key
    assert put_part(video_id, 1, os.urandom(PART)) == 204
    assert client.delete(f"/api/videos/{video_id}").status_code == 204
    assert load(video_id) is None
    assert get_s3_client().list_multipart_uploads(Bucket=get_settings().s3_bucket).get("Uploads", []) == []
    with pytest.raises(ClientError):
        get_s3_client().head_object(Bucket=get_settings().s3_bucket, Key=key)
    assert put_part(video_id, 2, b"x") == 404


def test_unknown_videos_are_not_found() -> None:
    missing = uuid.uuid4()
    assert client.post(f"/api/videos/{missing}/complete").status_code == 404
    assert client.delete(f"/api/videos/{missing}").status_code == 404
    assert client.post("/api/videos/not-a-uuid/complete").status_code == 422
