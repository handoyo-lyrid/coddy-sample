import uuid
from datetime import datetime, timedelta, timezone

import pytest
import sqlalchemy
from fastapi.testclient import TestClient

from app.db import get_engine, get_session_factory
from app.main import app
from app.models import Clip, Video

pytestmark = pytest.mark.usefixtures("clean_library")

client = TestClient(app)

BASE = datetime(2026, 7, 1, 12, 0, 0, tzinfo=timezone.utc)


def add_video(**values: object) -> str:
    """Store a ready video of 30 seconds, with the given fields changed, and return its id."""
    video_id = uuid.uuid4()
    fields: dict[str, object] = {
        "id": video_id,
        "filename": "holiday.mov",
        "size_bytes": 1000,
        "original_key": f"originals/{video_id}/original.mov",
        "part_size": 16 * 1024 * 1024,
        "status": "ready",
        "duration_seconds": 30.0,
    }
    fields.update(values)
    with get_session_factory()() as session:
        session.add(Video(**fields))
        session.commit()
    return str(video_id)


def add_clip(video_id: str, minutes: int) -> str:
    """Store a clip of the video that was created `minutes` after BASE, and return its id."""
    clip_id = uuid.uuid4()
    with get_session_factory()() as session:
        session.add(
            Clip(
                id=clip_id,
                video_id=uuid.UUID(video_id),
                name=f"clip {minutes}",
                start_seconds=1.0,
                end_seconds=2.0,
                created_at=BASE + timedelta(minutes=minutes),
            )
        )
        session.commit()
    return str(clip_id)


def new_clip(video_id: str, **changes: object) -> dict[str, object]:
    """The body of a request for seconds 10 to 20 of the video, with the given fields changed."""
    body: dict[str, object] = {"video_id": video_id, "name": "First steps", "start_seconds": 10, "end_seconds": 20}
    body.update(changes)
    return body


def jobs() -> list[tuple[str, dict]]:
    """Return kind and payload of every job in the queue."""
    with get_engine().connect() as connection:
        return [tuple(row) for row in connection.execute(sqlalchemy.text("SELECT kind, payload FROM jobs ORDER BY id"))]


def test_creating_a_clip_stores_it_and_queues_its_export() -> None:
    video_id = add_video()
    response = client.post("/api/clips", json=new_clip(video_id))
    assert response.status_code == 201
    clip = response.json()
    assert uuid.UUID(clip["id"])
    assert clip == {
        "id": clip["id"],
        "video_id": video_id,
        "name": "First steps",
        "start_seconds": 10.0,
        "end_seconds": 20.0,
        "status": "processing",
        "duration_seconds": None,
        "width": None,
        "height": None,
        "size_bytes": None,
        "error": None,
        "created_at": clip["created_at"],
        "file_url": None,
    }
    assert jobs() == [("export_clip", {"clip_id": clip["id"]})]
    assert client.get(f"/api/clips/{clip['id']}").json() == clip


def test_the_name_is_trimmed() -> None:
    response = client.post("/api/clips", json=new_clip(add_video(), name="  First steps \n"))
    assert response.status_code == 201
    assert response.json()["name"] == "First steps"


def test_an_end_past_the_end_of_the_video_is_moved_to_the_end() -> None:
    response = client.post("/api/clips", json=new_clip(add_video(), start_seconds=25, end_seconds=30.04))
    assert response.status_code == 201
    assert (response.json()["start_seconds"], response.json()["end_seconds"]) == (25.0, 30.0)


def test_a_clip_of_an_unknown_video_is_not_found() -> None:
    response = client.post("/api/clips", json=new_clip(str(uuid.uuid4())))
    assert response.status_code == 404
    assert response.json() == {"detail": "video not found"}
    assert jobs() == []


@pytest.mark.parametrize("status", ["uploading", "processing", "failed"])
def test_a_clip_needs_a_ready_video(status: str) -> None:
    response = client.post("/api/clips", json=new_clip(add_video(status=status, duration_seconds=None)))
    assert response.status_code == 409
    assert response.json() == {"detail": "video is not ready"}
    assert jobs() == []


@pytest.mark.parametrize(
    ("changes", "detail"),
    [
        ({"name": "   "}, "name is empty"),
        ({"start_seconds": 30, "end_seconds": 40}, "start is past the end of the video"),
        ({"start_seconds": 31, "end_seconds": 40}, "start is past the end of the video"),
        ({"start_seconds": 10, "end_seconds": 10.4}, "a clip must be at least 0.5 seconds long"),
        ({"start_seconds": 10, "end_seconds": 5}, "a clip must be at least 0.5 seconds long"),
        ({"start_seconds": 29.8, "end_seconds": 40}, "a clip must be at least 0.5 seconds long"),
    ],
)
def test_a_clip_that_makes_no_sense_is_refused_with_a_reason(changes: dict[str, object], detail: str) -> None:
    response = client.post("/api/clips", json=new_clip(add_video(), **changes))
    assert response.status_code == 422
    assert response.json() == {"detail": detail}
    assert jobs() == []


@pytest.mark.parametrize(
    "changes",
    [
        {"name": ""},
        {"name": "x" * 201},
        {"start_seconds": -1},
        {"end_seconds": 0},
        {"start_seconds": "soon"},
        {"video_id": "not-an-id"},
    ],
)
def test_a_malformed_request_is_refused(changes: dict[str, object]) -> None:
    body = new_clip(add_video())
    body.update(changes)
    response = client.post("/api/clips", json=body)
    assert response.status_code == 422
    assert jobs() == []


def test_a_request_without_a_field_is_refused() -> None:
    body = new_clip(add_video())
    del body["end_seconds"]
    assert client.post("/api/clips", json=body).status_code == 422


def test_a_name_of_200_characters_is_accepted() -> None:
    response = client.post("/api/clips", json=new_clip(add_video(), name="x" * 200))
    assert response.status_code == 201


def test_no_clips() -> None:
    response = client.get("/api/clips")
    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0}


def test_clips_are_listed_newest_first_and_can_be_paged() -> None:
    video_id = add_video()
    oldest, middle, newest = add_clip(video_id, 1), add_clip(video_id, 2), add_clip(video_id, 3)
    body = client.get("/api/clips").json()
    assert body["total"] == 3
    assert [item["id"] for item in body["items"]] == [newest, middle, oldest]
    second = client.get("/api/clips", params={"limit": 2, "offset": 2}).json()
    assert [item["id"] for item in second["items"]] == [oldest]
    assert second["total"] == 3


def test_the_list_can_be_limited_to_one_video() -> None:
    first_video, second_video = add_video(), add_video()
    mine = add_clip(first_video, 1)
    add_clip(second_video, 2)
    body = client.get("/api/clips", params={"video_id": first_video}).json()
    assert body["total"] == 1
    assert [item["id"] for item in body["items"]] == [mine]
    assert client.get("/api/clips", params={"video_id": str(uuid.uuid4())}).json() == {"items": [], "total": 0}


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 201}, {"offset": -1}, {"video_id": "not-an-id"}])
def test_bad_list_parameters_are_refused(params: dict[str, object]) -> None:
    assert client.get("/api/clips", params=params).status_code == 422


def test_an_unknown_clip_is_not_found() -> None:
    response = client.get(f"/api/clips/{uuid.uuid4()}")
    assert response.status_code == 404
    assert response.json() == {"detail": "clip not found"}


def test_a_ready_clip_has_a_file_url() -> None:
    video_id = add_video()
    clip_id = add_clip(video_id, 1)
    with get_session_factory()() as session:
        clip = session.get(Clip, uuid.UUID(clip_id))
        assert clip is not None
        clip.status = "ready"
        clip.export_key = f"clips/{clip_id}.mp4"
        clip.duration_seconds = 1.0
        clip.width = 640
        clip.height = 360
        clip.size_bytes = 4321
        session.commit()
    body = client.get(f"/api/clips/{clip_id}").json()
    assert body["file_url"] == f"/api/clips/{clip_id}/file"
    assert (body["status"], body["duration_seconds"], body["width"], body["height"], body["size_bytes"]) == ("ready", 1.0, 640, 360, 4321)
