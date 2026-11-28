import os
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import worker
from app.config import get_settings
from app.db import get_session_factory
from app.delivery import parse_range
from app.main import app
from app.media import probe
from app.models import Video
from app.storage import get_s3_client
from tests.clips import make_plain_clip

pytestmark = pytest.mark.usefixtures("clean_library")

client = TestClient(app)

THUMBNAIL = b"\xff\xd8" + os.urandom(1000)
PREVIEW = os.urandom(300_000)
SIZE = len(PREVIEW)


def add_video(status: str = "ready", store: bool = True) -> str:
    video_id = uuid.uuid4()
    thumbnail_key = f"thumbnails/{video_id}.jpg"
    preview_key = f"previews/{video_id}.mp4"
    if store:
        bucket = get_settings().s3_bucket
        get_s3_client().put_object(Bucket=bucket, Key=thumbnail_key, Body=THUMBNAIL, ContentType="image/jpeg")
        get_s3_client().put_object(Bucket=bucket, Key=preview_key, Body=PREVIEW, ContentType="video/mp4")
    with get_session_factory()() as session:
        session.add(
            Video(
                id=video_id,
                filename="clip.mov",
                size_bytes=1,
                original_key=f"originals/{video_id}/original.mov",
                part_size=16 * 1024 * 1024,
                status=status,
                thumbnail_key=thumbnail_key,
                preview_key=preview_key,
            )
        )
        session.commit()
    return str(video_id)


def test_thumbnail_is_served_whole() -> None:
    response = client.get(f"/api/videos/{add_video()}/thumbnail")
    assert response.status_code == 200
    assert response.content == THUMBNAIL
    assert response.headers["content-type"] == "image/jpeg"
    assert response.headers["content-length"] == str(len(THUMBNAIL))
    assert response.headers["accept-ranges"] == "bytes"


def test_preview_is_served_whole() -> None:
    response = client.get(f"/api/videos/{add_video()}/preview")
    assert response.status_code == 200
    assert response.content == PREVIEW
    assert response.headers["content-type"] == "video/mp4"
    assert response.headers["content-length"] == str(SIZE)
    assert response.headers["accept-ranges"] == "bytes"
    assert "content-range" not in response.headers


@pytest.mark.parametrize(
    ("header", "start", "end"),
    [
        ("bytes=100-199", 100, 199),
        ("bytes=0-0", 0, 0),
        (f"bytes={SIZE - 10}-", SIZE - 10, SIZE - 1),
        ("bytes=-10", SIZE - 10, SIZE - 1),
        (f"bytes={SIZE - 10}-999999999", SIZE - 10, SIZE - 1),
        (f"bytes=-{SIZE * 2}", 0, SIZE - 1),
    ],
)
def test_a_byte_range_of_the_preview(header: str, start: int, end: int) -> None:
    response = client.get(f"/api/videos/{add_video()}/preview", headers={"Range": header})
    assert response.status_code == 206
    assert response.content == PREVIEW[start : end + 1]
    assert response.headers["content-range"] == f"bytes {start}-{end}/{SIZE}"
    assert response.headers["content-length"] == str(end - start + 1)
    assert response.headers["content-type"] == "video/mp4"


@pytest.mark.parametrize("header", [f"bytes={SIZE}-", f"bytes={SIZE + 5}-{SIZE + 9}", "bytes=20-10", "bytes=-0"])
def test_a_range_that_cannot_be_served(header: str) -> None:
    response = client.get(f"/api/videos/{add_video()}/preview", headers={"Range": header})
    assert response.status_code == 416
    assert response.headers["content-range"] == f"bytes */{SIZE}"


@pytest.mark.parametrize("header", ["bytes=abc", "bytes=0-1,5-6", "items=0-5", "bytes=-"])
def test_a_range_header_that_is_not_understood_is_ignored(header: str) -> None:
    response = client.get(f"/api/videos/{add_video()}/preview", headers={"Range": header})
    assert response.status_code == 200
    assert response.content == PREVIEW


def test_media_of_a_video_that_is_not_ready_is_not_found() -> None:
    for status in ("uploading", "processing", "failed"):
        video_id = add_video(status=status)
        assert client.get(f"/api/videos/{video_id}/thumbnail").status_code == 404
        assert client.get(f"/api/videos/{video_id}/preview").status_code == 404


def test_missing_media_is_not_found() -> None:
    video_id = add_video(store=False)
    assert client.get(f"/api/videos/{video_id}/thumbnail").status_code == 404
    assert client.get(f"/api/videos/{video_id}/preview").status_code == 404
    assert client.get(f"/api/videos/{uuid.uuid4()}/preview").status_code == 404


def test_parse_range() -> None:
    assert parse_range(None, 100) is None
    assert parse_range("", 100) is None
    assert parse_range("bytes=0-49", 100) == (0, 49)
    assert parse_range(" bytes=50- ", 100) == (50, 99)
    assert parse_range("bytes=-1", 100) == (99, 99)


def test_an_uploaded_clip_can_be_played_from_the_library(tmp_path: Path) -> None:
    data = make_plain_clip(tmp_path / "plain.mp4").read_bytes()
    started = client.post("/api/videos", json={"filename": "holiday.mp4", "size_bytes": len(data)}).json()
    video_id = started["video"]["id"]
    assert client.put(f"/api/videos/{video_id}/parts/1", content=data).status_code == 204
    assert client.post(f"/api/videos/{video_id}/complete").status_code == 200
    with get_session_factory()() as session:
        assert worker.run_once(session, "test-worker") is True

    video = client.get("/api/videos").json()["items"][0]
    assert (video["id"], video["status"]) == (video_id, "ready")
    assert video["duration_seconds"] == pytest.approx(3.0, abs=0.1)

    thumbnail = client.get(video["thumbnail_url"])
    assert thumbnail.status_code == 200
    assert thumbnail.headers["content-type"] == "image/jpeg"
    assert thumbnail.content[:2] == b"\xff\xd8"

    preview = client.get(video["preview_url"])
    assert preview.status_code == 200
    downloaded = tmp_path / "preview.mp4"
    downloaded.write_bytes(preview.content)
    info = probe(str(downloaded))
    assert (info.video_codec, info.width, info.height) == ("h264", 640, 360)
    assert info.duration_seconds == pytest.approx(3.0, abs=0.2)
    assert 0 <= preview.content.find(b"moov") < preview.content.find(b"mdat")

    first_kilobyte = client.get(video["preview_url"], headers={"Range": "bytes=0-1023"})
    assert first_kilobyte.status_code == 206
    assert first_kilobyte.content == preview.content[:1024]
