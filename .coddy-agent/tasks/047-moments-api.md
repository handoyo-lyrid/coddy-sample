# 047: The moments API: list, adjust, dismiss and accept moments; start an analysis

## Goal
The page can now get a video's candidate moments and save what a person decides about each one. A new router module `backend/app/moment_routes.py` has four routes; `backend/app/schemas.py` gets the JSON shapes; the rules for a new clip move out of the clip route into two helpers in `backend/app/clips.py` so that accepting a moment makes its clip exactly as `POST /api/clips` does; a video as the API returns it gains its analysis state.

## Context
- Moments are rows of the model `Moment` in `backend/app/models.py`: `id`, `video_id`, `rank`, `score`, `reason`, `signals` (a JSON list of dicts with the keys `kind`, `start_seconds`, `end_seconds`, `strength`, `detail`), `suggested_start_seconds`, `suggested_end_seconds`, `start_seconds`, `end_seconds`, `status` (`suggested`, `accepted`, `dismissed`), `clip_id`, `created_at`, `updated_at`. The video has `analysis_status` (null, `queued`, `done`, `failed`) and `analysis_error`. The analysis job `analyse_video` (in `backend/app/processing.py`) writes them.
- The API shape is decided (decision 32 in `.coddy-agent/DECISIONS.md`); every route, status code and error text is below. Nothing is exported before a person accepts a moment (the owner's rule).
- Follow the pattern of `backend/app/clips.py` for a router module: an `APIRouter`, `Depends(get_session)`, `HTTPException` with a plain `detail`.
- The change to `backend/app/clips.py` must not change how `POST /api/clips` behaves: the existing tests in `backend/tests/test_clips_api.py` must pass unchanged.
- One existing test compares a whole video as the API returns it, so it gets the two new keys (`backend/tests/test_library_api.py`, below). No other existing test changes.

## Files

### Change `backend/app/schemas.py`
Five changes.

1. The module docstring becomes exactly `"""The JSON shapes of the API for videos, clips and moments: request and response bodies."""`.
2. The imports become:

```python
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.models import Clip, Moment, Video
```

3. In the class `VideoOut`, the docstring's last sentence is ``... `thumbnail_url` and `preview_url` are paths under `/api/videos/` and are only set for a ready video.`` Add after it, inside the docstring: ``` `analysis_status` is null for a video that was never analysed, then `queued`, `done` or `failed`; `analysis_error` says why the analysis failed.``` (wrapped like the lines around it). After the field `preview_url: str | None` add the two fields `analysis_status: str | None` and `analysis_error: str | None`.
4. In `video_to_out`, after the `preview_url=...` argument add `analysis_status=video.analysis_status,` and `analysis_error=video.analysis_error,`.
5. Add at the end of the file, after `clip_to_out`, with two empty lines before it, exactly:

```python
class SignalOut(BaseModel):
    """One event a moment was built from: its kind (`loud`, `crowd`, `speech` or `scene`), where it is
    in the video, its strength from 0 to 1, and the sentence it adds to the reason."""

    kind: str
    start_seconds: float
    end_seconds: float
    strength: float
    detail: str


class MomentOut(BaseModel):
    """A candidate moment as the API returns it.

    `rank` is 1 for the best moment of its video and `score` is from 0 to 1. `suggested_start_seconds`
    and `suggested_end_seconds` are what the analysis proposed; `start_seconds` and `end_seconds` are
    the range as the person adjusted it. `status` is `suggested`, `accepted` or `dismissed`, and
    `clip_id` is the clip made when it was accepted.
    """

    id: uuid.UUID
    video_id: uuid.UUID
    rank: int
    score: float
    reason: str
    signals: list[SignalOut]
    suggested_start_seconds: float
    suggested_end_seconds: float
    start_seconds: float
    end_seconds: float
    status: str
    clip_id: uuid.UUID | None
    updated_at: datetime


class VideoMoments(BaseModel):
    """The answer to `GET /api/videos/{id}/moments`: the state of the video's analysis and its moments,
    best first."""

    analysis_status: str | None
    analysis_error: str | None
    items: list[MomentOut]


class MomentUpdate(BaseModel):
    """The body of `PATCH /api/moments/{id}`. Every field may be left out, and then keeps its value.

    `start_seconds` and `end_seconds` adjust the range; `status` dismisses the moment or undoes that.
    """

    start_seconds: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    end_seconds: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    status: Literal["suggested", "dismissed"] | None = None


class MomentAccept(BaseModel):
    """The body of `POST /api/moments/{id}/accept`: the name of the clip (1 to 200 characters) and,
    optionally, a range that replaces the moment's own."""

    name: str = Field(min_length=1, max_length=200)
    start_seconds: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    end_seconds: float | None = Field(default=None, gt=0, allow_inf_nan=False)


class AcceptedMoment(BaseModel):
    """The answer to accepting a moment: the moment as it is now, and the clip that was created."""

    moment: MomentOut
    clip: ClipOut


def moment_to_out(moment: Moment) -> MomentOut:
    """Convert a database row into the shape the API returns."""
    return MomentOut(
        id=moment.id,
        video_id=moment.video_id,
        rank=moment.rank,
        score=moment.score,
        reason=moment.reason,
        signals=[SignalOut(**signal) for signal in moment.signals],
        suggested_start_seconds=moment.suggested_start_seconds,
        suggested_end_seconds=moment.suggested_end_seconds,
        start_seconds=moment.start_seconds,
        end_seconds=moment.end_seconds,
        status=moment.status,
        clip_id=moment.clip_id,
        updated_at=moment.updated_at,
    )
```

### Change `backend/app/clips.py`
Replace the whole function `create_clip`, with its `@router.post("", status_code=201)` line, by exactly this (two helpers, then the route that uses them):

```python
def checked_range(video: Video, start_seconds: float, end_seconds: float) -> tuple[float, float]:
    """Return the range of a clip of the video, with an end past the end of the video moved to the end.

    The end is moved because a person marks positions on the preview, which may be a frame longer
    than the original.
    Raises HTTPException 422 when the start lies at or past the end of the video, or when the range
    would be shorter than MIN_CLIP_SECONDS.
    """
    if start_seconds >= video.duration_seconds:
        raise HTTPException(status_code=422, detail="start is past the end of the video")
    end_seconds = min(end_seconds, video.duration_seconds)
    if end_seconds - start_seconds < MIN_CLIP_SECONDS:
        raise HTTPException(
            status_code=422, detail=f"a clip must be at least {MIN_CLIP_SECONDS} seconds long"
        )
    return start_seconds, end_seconds


def new_clip(session: Session, video: Video, name: str, start_seconds: float, end_seconds: float) -> Clip:
    """Add a clip of the video to the session and queue its export, without committing.

    Records only what the person asked for; the worker makes the file. The name is trimmed and the
    range goes through checked_range. The caller commits, so that the clip, its export job and any
    other change of the same request are stored together or not at all.
    Raises HTTPException 409 when the video is not ready.
    Raises HTTPException 422 when the name is empty once trimmed, and the errors of checked_range.
    """
    if video.status != "ready" or video.duration_seconds is None:
        raise HTTPException(status_code=409, detail="video is not ready")
    name = name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="name is empty")
    start_seconds, end_seconds = checked_range(video, start_seconds, end_seconds)
    clip = Clip(
        id=uuid.uuid4(),
        video_id=video.id,
        name=name,
        start_seconds=start_seconds,
        end_seconds=end_seconds,
    )
    session.add(clip)
    jobqueue.enqueue(session, "export_clip", {"clip_id": str(clip.id)})
    return clip


@router.post("", status_code=201)
def create_clip(body: ClipCreate, session: Session = Depends(get_session)) -> ClipOut:
    """Create a clip and queue its export.

    Raises HTTPException 404 when the video is unknown, and the errors of new_clip: 409 when the
    video is not ready, 422 for an empty name or a range that does not fit.
    """
    video = session.get(Video, body.video_id)
    if video is None:
        raise HTTPException(status_code=404, detail="video not found")
    clip = new_clip(session, video, body.name, body.start_seconds, body.end_seconds)
    session.commit()
    return clip_to_out(clip)
```

Nothing else in the file changes. The error texts and status codes are the same as before; only where they are raised has moved.

### Create `backend/app/moment_routes.py`
1. The module docstring, exactly:

```python
"""The routes for candidate moments: list a video's moments, start its analysis, and save what a person
decides about each moment (adjust, dismiss, restore, accept).

Accepting a moment creates a clip exactly as `POST /api/clips` does; nothing is exported before a
person accepts (the owner's rule: the app suggests, a person decides).
"""
```

2. Imports: `uuid`; `APIRouter`, `Depends`, `HTTPException` from `fastapi`; `select` from `sqlalchemy`; `Session` from `sqlalchemy.orm`; `jobqueue` from `app`; `checked_range` and `new_clip` from `app.clips`; `get_session` from `app.db`; `Moment` and `Video` from `app.models`; from `app.schemas`: `AcceptedMoment`, `MomentAccept`, `MomentOut`, `MomentUpdate`, `VideoMoments`, `VideoOut`, `clip_to_out`, `moment_to_out`, `video_to_out`.

3. `router = APIRouter(prefix="/api")`.

4. Two helpers, each with a docstring that says what it returns and one `Raises ...` sentence per error:
- `get_video_or_404(session: Session, video_id: uuid.UUID) -> Video`: `session.get(Video, video_id)`; 404 with detail `video not found` when it is `None`.
- `get_open_moment_or_error(session: Session, moment_id: uuid.UUID) -> Moment`: `session.get(Moment, moment_id)`; 404 with detail `moment not found` when it is `None`; 409 with detail `moment is already accepted` when its status is `accepted` (its clip exists, so the decision is final: say so in the docstring).

5. Four routes. Each has a docstring that says what it does and one `Raises HTTPException ...` sentence per error, in the style of `backend/app/clips.py`.

| Route | Function | Steps |
|---|---|---|
| `@router.get("/videos/{video_id}/moments")` | `list_moments(video_id: uuid.UUID, session: Session = Depends(get_session)) -> VideoMoments` | Get the video with `get_video_or_404`. Select its moments ordered by `Moment.rank`. Return `VideoMoments(analysis_status=video.analysis_status, analysis_error=video.analysis_error, items=[moment_to_out(m) for m in moments])`. Dismissed moments are included. |
| `@router.post("/videos/{video_id}/analysis", status_code=202)` | `start_analysis(video_id: uuid.UUID, session: Session = Depends(get_session)) -> VideoOut` | Get the video with `get_video_or_404`. 409 `video is not ready` when `video.status != "ready"`; 409 `analysis is already queued` when `video.analysis_status == "queued"`; 409 `video is already analysed` when it is `"done"` (checked in this order). Otherwise set `analysis_status = "queued"` and `analysis_error = None`, `jobqueue.enqueue(session, "analyse_video", {"video_id": str(video.id)})`, commit, and return `video_to_out(video)`. The docstring says that an analysed video is not analysed again so that a person's decisions are never replaced. |
| `@router.patch("/moments/{moment_id}")` | `update_moment(moment_id: uuid.UUID, body: MomentUpdate, session: Session = Depends(get_session)) -> MomentOut` | Get the moment with `get_open_moment_or_error`. When `body.start_seconds` or `body.end_seconds` is not `None`: get its video (`session.get(Video, moment.video_id)`), take each given value or else the moment's current one, and set `moment.start_seconds, moment.end_seconds = checked_range(video, start, end)`. When `body.status` is not `None`, set `moment.status = body.status`. Commit and return `moment_to_out(moment)`. A field left out keeps its value; `suggested_start_seconds` and `suggested_end_seconds` never change. |
| `@router.post("/moments/{moment_id}/accept", status_code=201)` | `accept_moment(moment_id: uuid.UUID, body: MomentAccept, session: Session = Depends(get_session)) -> AcceptedMoment` | Get the moment with `get_open_moment_or_error` and its video. `start` is `body.start_seconds` when given, else `moment.start_seconds`; the same for `end`. `clip = new_clip(session, video, body.name, start, end)` (it raises the errors of a new clip before anything changes). Then set `moment.start_seconds = clip.start_seconds`, `moment.end_seconds = clip.end_seconds`, `moment.status = "accepted"`, `moment.clip_id = clip.id`; commit; return `AcceptedMoment(moment=moment_to_out(moment), clip=clip_to_out(clip))`. A dismissed moment can be accepted too. |

### Change `backend/app/main.py`
Add the import `from app.moment_routes import router as moment_router` after the line that imports `delivery_router`, and `app.include_router(moment_router)` after `app.include_router(clips_router)`. Nothing else changes.

### Change `backend/tests/test_library_api.py`
In `test_a_video_that_is_not_ready_has_no_media_urls`, the expected dictionary ends with `"thumbnail_url": None,` and `"preview_url": None,`. Add two entries after them, `"analysis_status": None,` and `"analysis_error": None,`, indented like the others. Nothing else in the file changes.

### Create `backend/tests/test_moments_api.py`
Exactly this content:

```python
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
```

## Constraints
- Python 3.13, FastAPI, pydantic 2. No new dependencies.
- Do not create or change any file other than the six named above and your report. In particular do not change `backend/tests/test_clips_api.py`.
- The files this spec gives complete contain a few lines longer than 110 characters. Keep them as given.

## Settings
- runMinutes: 9
- reason: this machine has no dispatcher, so the supervisor starts the coder in the foreground, and its tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order.

- `docker compose build backend`: exit code 0.
- `docker compose run --rm backend pytest -q tests/test_moments_api.py tests/test_clips_api.py tests/test_library_api.py tests/test_documentation.py`: exit code 0, and the last line of the output contains `85 passed`. (Before this task `tests/test_moments_api.py` does not exist.)
