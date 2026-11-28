import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.db import get_session_factory
from app.main import app
from app.models import Video

pytestmark = pytest.mark.usefixtures("clean_library")

client = TestClient(app)

BASE = datetime(2026, 7, 1, 12, 0, 0, tzinfo=timezone.utc)


def add_video(minutes: int = 0, **values: object) -> str:
    video_id = uuid.uuid4()
    fields: dict[str, object] = {
        "id": video_id,
        "filename": f"clip-{minutes}.mov",
        "size_bytes": 1000 + minutes,
        "original_key": f"originals/{video_id}/original.mov",
        "part_size": 16 * 1024 * 1024,
        "status": "processing",
        "created_at": BASE + timedelta(minutes=minutes),
    }
    fields.update(values)
    with get_session_factory()() as session:
        session.add(Video(**fields))
        session.commit()
    return str(video_id)


def test_an_empty_library() -> None:
    response = client.get("/api/videos")
    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0}


def test_videos_are_listed_newest_first() -> None:
    oldest, middle, newest = add_video(1), add_video(2), add_video(3)
    body = client.get("/api/videos").json()
    assert body["total"] == 3
    assert [item["id"] for item in body["items"]] == [newest, middle, oldest]


def test_the_list_can_be_paged() -> None:
    oldest, middle, newest = add_video(1), add_video(2), add_video(3)
    first = client.get("/api/videos", params={"limit": 2}).json()
    assert [item["id"] for item in first["items"]] == [newest, middle]
    assert first["total"] == 3
    second = client.get("/api/videos", params={"limit": 2, "offset": 2}).json()
    assert [item["id"] for item in second["items"]] == [oldest]
    assert second["total"] == 3
    assert client.get("/api/videos", params={"offset": 10}).json() == {"items": [], "total": 3}


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 201}, {"offset": -1}, {"limit": "many"}])
def test_bad_paging_is_rejected(params: dict) -> None:
    assert client.get("/api/videos", params=params).status_code == 422


def test_a_video_that_is_not_ready_has_no_media_urls() -> None:
    video_id = add_video(1, status="processing")
    response = client.get(f"/api/videos/{video_id}")
    assert response.status_code == 200
    assert response.json() == {
        "id": video_id,
        "filename": "clip-1.mov",
        "status": "processing",
        "size_bytes": 1001,
        "duration_seconds": None,
        "width": None,
        "height": None,
        "recorded_at": None,
        "created_at": "2026-07-01T12:01:00Z",
        "error": None,
        "thumbnail_url": None,
        "preview_url": None,
        "analysis_status": None,
        "analysis_error": None,
    }


def test_a_ready_video_has_metadata_and_media_urls() -> None:
    video_id = add_video(
        2,
        status="ready",
        duration_seconds=12.5,
        width=1080,
        height=1920,
        recorded_at=datetime(2026, 6, 30, 9, 15, 0, tzinfo=timezone.utc),
        thumbnail_key="thumbnails/x.jpg",
        preview_key="previews/x.mp4",
    )
    body = client.get(f"/api/videos/{video_id}").json()
    assert (body["status"], body["duration_seconds"], body["width"], body["height"]) == ("ready", 12.5, 1080, 1920)
    assert body["recorded_at"] == "2026-06-30T09:15:00Z"
    assert body["thumbnail_url"] == f"/api/videos/{video_id}/thumbnail"
    assert body["preview_url"] == f"/api/videos/{video_id}/preview"
    assert client.get("/api/videos").json()["items"][0] == body


def test_a_failed_video_shows_its_error() -> None:
    video_id = add_video(1, status="failed", error="the file has no video stream")
    body = client.get(f"/api/videos/{video_id}").json()
    assert (body["status"], body["error"]) == ("failed", "the file has no video stream")
    assert body["thumbnail_url"] is None and body["preview_url"] is None


def test_unknown_videos_are_not_found() -> None:
    assert client.get(f"/api/videos/{uuid.uuid4()}").status_code == 404
    assert client.get("/api/videos/not-a-uuid").status_code == 422
