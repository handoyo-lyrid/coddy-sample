import uuid

import pytest
import sqlalchemy
from fastapi.testclient import TestClient

from app.db import get_engine, get_session_factory
from app.main import app
from app.models import Moment, Video

pytestmark = pytest.mark.usefixtures("clean_library")

client = TestClient(app)

LOUD = {"kind": "loud", "start_seconds": 12.0, "end_seconds": 16.0, "strength": 1.0, "detail": "Loud: 30 dB louder."}


def add_video(**values: object) -> str:
    """Store a ready, analysed video of 30 seconds, with the given fields changed, and return its id."""
    video_id = uuid.uuid4()
    fields: dict[str, object] = {
        "id": video_id,
        "filename": "holiday.mov",
        "size_bytes": 1000,
        "original_key": f"originals/{video_id}/original.mov",
        "part_size": 16 * 1024 * 1024,
        "status": "ready",
        "duration_seconds": 30.0,
        "analysis_status": "done",
    }
    fields.update(values)
    with get_session_factory()() as session:
        session.add(Video(**fields))
        session.commit()
    return str(video_id)


def add_moment(video_id: str, rank: int, start: float, end: float, **values: object) -> str:
    """Store a suggested moment of the video, with the given fields changed, and return its id."""
    moment_id = uuid.uuid4()
    fields: dict[str, object] = {
        "id": moment_id,
        "video_id": uuid.UUID(video_id),
        "rank": rank,
        "score": round(1.0 - rank / 10, 3),
        "reason": f"Reason {rank}.",
        "signals": [LOUD],
        "suggested_start_seconds": start,
        "suggested_end_seconds": end,
        "start_seconds": start,
        "end_seconds": end,
    }
    fields.update(values)
    with get_session_factory()() as session:
        session.add(Moment(**fields))
        session.commit()
    return str(moment_id)


def jobs() -> list[tuple[str, dict]]:
    """Return kind and payload of every job in the queue."""
    with get_engine().connect() as connection:
        return [tuple(row) for row in connection.execute(sqlalchemy.text("SELECT kind, payload FROM jobs ORDER BY id"))]


def test_a_video_lists_its_moments_best_first() -> None:
    video_id = add_video()
    second = add_moment(video_id, 2, 20.0, 25.0)
    first = add_moment(video_id, 1, 11.0, 17.0)
    response = client.get(f"/api/videos/{video_id}/moments")
    assert response.status_code == 200
    body = response.json()
    assert (body["analysis_status"], body["analysis_error"]) == ("done", None)
    assert [item["id"] for item in body["items"]] == [first, second]
    item = body["items"][0]
    assert {key: item[key] for key in item if key != "updated_at"} == {
        "id": first,
        "video_id": video_id,
        "rank": 1,
        "score": 0.9,
        "reason": "Reason 1.",
        "signals": [LOUD],
        "suggested_start_seconds": 11.0,
        "suggested_end_seconds": 17.0,
        "start_seconds": 11.0,
        "end_seconds": 17.0,
        "status": "suggested",
        "clip_id": None,
    }


def test_a_video_that_was_never_analysed_has_no_moments() -> None:
    video_id = add_video(analysis_status=None)
    assert client.get(f"/api/videos/{video_id}/moments").json() == {
        "analysis_status": None,
        "analysis_error": None,
        "items": [],
    }
    video = client.get(f"/api/videos/{video_id}").json()
    assert (video["analysis_status"], video["analysis_error"]) == (None, None)


def test_the_moments_of_an_unknown_video_are_not_found() -> None:
    response = client.get(f"/api/videos/{uuid.uuid4()}/moments")
    assert (response.status_code, response.json()) == (404, {"detail": "video not found"})


def test_an_analysis_can_be_started_for_a_video_that_never_had_one() -> None:
    video_id = add_video(analysis_status=None)
    response = client.post(f"/api/videos/{video_id}/analysis")
    assert response.status_code == 202
    assert response.json()["analysis_status"] == "queued"
    assert jobs() == [("analyse_video", {"video_id": video_id})]


def test_a_failed_analysis_can_be_tried_again() -> None:
    video_id = add_video(analysis_status="failed", analysis_error="ffmpeg failed: broken")
    response = client.post(f"/api/videos/{video_id}/analysis")
    assert response.status_code == 202
    assert (response.json()["analysis_status"], response.json()["analysis_error"]) == ("queued", None)


@pytest.mark.parametrize(
    ("values", "detail"),
    [
        ({"analysis_status": "queued"}, "analysis is already queued"),
        ({"analysis_status": "done"}, "video is already analysed"),
        ({"status": "processing", "analysis_status": None}, "video is not ready"),
    ],
)
def test_an_analysis_is_not_started_twice_or_too_early(values: dict[str, object], detail: str) -> None:
    video_id = add_video(**values)
    response = client.post(f"/api/videos/{video_id}/analysis")
    assert (response.status_code, response.json()) == (409, {"detail": detail})
    assert jobs() == []


def test_an_analysis_of_an_unknown_video_is_not_found() -> None:
    assert client.post(f"/api/videos/{uuid.uuid4()}/analysis").status_code == 404


def test_dismissing_a_moment_is_saved_and_survives_a_restart() -> None:
    video_id = add_video()
    moment_id = add_moment(video_id, 1, 11.0, 17.0)
    response = client.patch(f"/api/moments/{moment_id}", json={"status": "dismissed"})
    assert (response.status_code, response.json()["status"]) == (200, "dismissed")
    # Every connection is closed and opened anew, as after a restart of the backend.
    get_engine().dispose()
    item = client.get(f"/api/videos/{video_id}/moments").json()["items"][0]
    assert (item["id"], item["status"]) == (moment_id, "dismissed")


def test_a_dismissed_moment_can_be_restored() -> None:
    moment_id = add_moment(add_video(), 1, 11.0, 17.0, status="dismissed")
    assert client.patch(f"/api/moments/{moment_id}", json={"status": "suggested"}).json()["status"] == "suggested"


def test_adjusting_a_moment_keeps_the_suggestion() -> None:
    moment_id = add_moment(add_video(), 1, 11.0, 17.0)
    body = client.patch(f"/api/moments/{moment_id}", json={"start_seconds": 12.5}).json()
    assert (body["start_seconds"], body["end_seconds"]) == (12.5, 17.0)
    assert (body["suggested_start_seconds"], body["suggested_end_seconds"]) == (11.0, 17.0)
    body = client.patch(f"/api/moments/{moment_id}", json={"end_seconds": 40.0}).json()
    assert (body["start_seconds"], body["end_seconds"]) == (12.5, 30.0)
    assert body["status"] == "suggested"


@pytest.mark.parametrize(
    ("body", "detail"),
    [
        ({"start_seconds": 30.0}, "start is past the end of the video"),
        ({"start_seconds": 16.8}, "a clip must be at least 0.5 seconds long"),
    ],
)
def test_an_adjustment_that_does_not_fit_is_refused(body: dict[str, object], detail: str) -> None:
    moment_id = add_moment(add_video(), 1, 11.0, 17.0)
    response = client.patch(f"/api/moments/{moment_id}", json=body)
    assert (response.status_code, response.json()) == (422, {"detail": detail})


@pytest.mark.parametrize("body", [{"status": "accepted"}, {"status": "bogus"}, {"start_seconds": -1}])
def test_an_update_the_api_does_not_know_is_refused(body: dict[str, object]) -> None:
    moment_id = add_moment(add_video(), 1, 11.0, 17.0)
    assert client.patch(f"/api/moments/{moment_id}", json=body).status_code == 422


def test_an_unknown_moment_is_not_found() -> None:
    assert client.patch(f"/api/moments/{uuid.uuid4()}", json={"status": "dismissed"}).status_code == 404
    assert client.post(f"/api/moments/{uuid.uuid4()}/accept", json={"name": "x"}).status_code == 404


def test_accepting_a_moment_makes_its_clip_and_queues_the_export() -> None:
    video_id = add_video()
    moment_id = add_moment(video_id, 1, 11.0, 17.0)
    response = client.post(f"/api/moments/{moment_id}/accept", json={"name": "  Cheering  "})
    assert response.status_code == 201
    moment, clip = response.json()["moment"], response.json()["clip"]
    assert (clip["video_id"], clip["name"], clip["start_seconds"], clip["end_seconds"]) == (video_id, "Cheering", 11.0, 17.0)
    assert clip["status"] == "processing"
    assert (moment["status"], moment["clip_id"]) == ("accepted", clip["id"])
    assert jobs() == [("export_clip", {"clip_id": clip["id"]})]
    assert client.get(f"/api/clips/{clip['id']}").json()["name"] == "Cheering"


def test_accepting_with_a_new_range_saves_it_on_the_moment_too() -> None:
    moment_id = add_moment(add_video(), 1, 11.0, 17.0, status="dismissed")
    body = {"name": "Dolphins", "start_seconds": 12.0, "end_seconds": 45.0}
    response = client.post(f"/api/moments/{moment_id}/accept", json=body)
    assert response.status_code == 201
    moment, clip = response.json()["moment"], response.json()["clip"]
    assert (clip["start_seconds"], clip["end_seconds"]) == (12.0, 30.0)
    assert (moment["start_seconds"], moment["end_seconds"], moment["status"]) == (12.0, 30.0, "accepted")
    assert (moment["suggested_start_seconds"], moment["suggested_end_seconds"]) == (11.0, 17.0)


def test_an_accepted_moment_cannot_be_changed_or_accepted_again() -> None:
    moment_id = add_moment(add_video(), 1, 11.0, 17.0)
    assert client.post(f"/api/moments/{moment_id}/accept", json={"name": "First"}).status_code == 201
    second = client.post(f"/api/moments/{moment_id}/accept", json={"name": "Second"})
    assert (second.status_code, second.json()) == (409, {"detail": "moment is already accepted"})
    change = client.patch(f"/api/moments/{moment_id}", json={"status": "dismissed"})
    assert (change.status_code, change.json()) == (409, {"detail": "moment is already accepted"})
    assert len(jobs()) == 1


@pytest.mark.parametrize(
    ("body", "status", "detail"),
    [
        ({"name": "   "}, 422, "name is empty"),
        ({"name": "Late", "start_seconds": 31.0}, 422, "start is past the end of the video"),
    ],
)
def test_an_acceptance_that_would_make_a_bad_clip_changes_nothing(body: dict[str, object], status: int, detail: str) -> None:
    video_id = add_video()
    moment_id = add_moment(video_id, 1, 11.0, 17.0)
    response = client.post(f"/api/moments/{moment_id}/accept", json=body)
    assert (response.status_code, response.json()) == (status, {"detail": detail})
    item = client.get(f"/api/videos/{video_id}/moments").json()["items"][0]
    assert (item["status"], item["clip_id"], item["start_seconds"]) == ("suggested", None, 11.0)
    assert jobs() == []
