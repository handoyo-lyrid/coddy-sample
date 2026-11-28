import uuid

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.db import get_session_factory
from app.main import app
from app.models import Video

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


def load(video_id: str) -> Video | None:
    with get_session_factory()() as session:
        return session.get(Video, uuid.UUID(video_id))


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
