# 031: API to create and list clips

## Goal
Three routes under `/api/clips`: create a clip (a named piece of a video, from one second to another), list clips, and get one clip. Creating a clip only records what the person asked for and puts an export job into the queue; the file itself is made by a later task. This task adds the routes in a new module, the JSON shapes, and their tests.

## Context
- The model `Clip` (table `clips`) and the model `Video` are in `backend/app/models.py`. The job queue is `backend/app/jobqueue.py`: `jobqueue.enqueue(session, kind, payload)` adds a job and does not commit, so the caller's commit writes the clip and its job together.
- Imitate `backend/app/videos.py` for everything about style: an `APIRouter` with a prefix, `Depends(get_session)`, `HTTPException` with a plain `detail`, docstrings that name what the route answers and each error with its status. Its routes `list_videos` and `get_video` are the closest patterns for the two `GET` routes here.
- The start and the end of a clip are seconds from the beginning of the video. A person marks them on the preview, whose length can differ from the original's by a frame. That is why an end that lies past the end of the video is not an error: it is moved to the end.
- Until the export exists (a later task), a created clip simply stays in the state `processing`.

## Files

### Change `backend/app/schemas.py`
Two changes.

1. The import line `from app.models import Video` becomes `from app.models import Clip, Video`.
2. Add this at the end of the file, with two empty lines before it:

```python
class ClipCreate(BaseModel):
    """The body of `POST /api/clips`.

    The video to cut from, the name of the moment (1 to 200 characters), and where the clip starts and
    ends, in seconds from the beginning of the video.
    """

    video_id: uuid.UUID
    name: str = Field(min_length=1, max_length=200)
    start_seconds: float = Field(ge=0, allow_inf_nan=False)
    end_seconds: float = Field(gt=0, allow_inf_nan=False)


class ClipOut(BaseModel):
    """A clip as the API returns it.

    `duration_seconds`, `width`, `height` and `size_bytes` describe the exported file and are null until
    the clip is ready. `error` is only set for a failed clip. `file_url` is the path of the exported
    file under `/api/clips/` and is only set for a ready clip.
    """

    id: uuid.UUID
    video_id: uuid.UUID
    name: str
    start_seconds: float
    end_seconds: float
    status: str
    duration_seconds: float | None
    width: int | None
    height: int | None
    size_bytes: int | None
    error: str | None
    created_at: datetime
    file_url: str | None


class ClipList(BaseModel):
    """One page of clips: the clips on it, and the number of clips that match the request."""

    items: list[ClipOut]
    total: int


def clip_to_out(clip: Clip) -> ClipOut:
    """Convert a database row into the shape the API returns.

    The file URL is set only when the clip is ready and its file exists, so a client never gets a link
    that would answer 404.
    """
    ready = clip.status == "ready"
    return ClipOut(
        id=clip.id,
        video_id=clip.video_id,
        name=clip.name,
        start_seconds=clip.start_seconds,
        end_seconds=clip.end_seconds,
        status=clip.status,
        duration_seconds=clip.duration_seconds,
        width=clip.width,
        height=clip.height,
        size_bytes=clip.size_bytes,
        error=clip.error,
        created_at=clip.created_at,
        file_url=f"/api/clips/{clip.id}/file" if ready and clip.export_key else None,
    )
```

### Create `backend/app/clips.py`
A module docstring first: the routes for clips under `/api/clips`; creating a clip only records what the person asked for and queues the export; the worker makes the file; the original video is only read.

Then:

```python
MIN_CLIP_SECONDS = 0.5

router = APIRouter(prefix="/api/clips")
```

with a `#` comment above `MIN_CLIP_SECONDS`: the shortest clip that can be made, in seconds.

**`get_clip_or_404(session: Session, clip_id: uuid.UUID) -> Clip`**: returns `session.get(Clip, clip_id)`, or raises `HTTPException(status_code=404, detail="clip not found")` when there is none.

**`POST ""`, status code 201: `create_clip(body: ClipCreate, session: Session = Depends(get_session)) -> ClipOut`**. Steps, in this order:

1. `video = session.get(Video, body.video_id)`. If there is none: 404, detail `video not found`.
2. If `video.status` is not `"ready"`, or `video.duration_seconds` is `None`: 409, detail `video is not ready`.
3. `name = body.name.strip()`. If it is empty: 422, detail `name is empty`.
4. If `body.start_seconds >= video.duration_seconds`: 422, detail `start is past the end of the video`.
5. `end_seconds = min(body.end_seconds, video.duration_seconds)`.
6. If `end_seconds - body.start_seconds < MIN_CLIP_SECONDS`: 422, detail `a clip must be at least 0.5 seconds long`. Build the text from `MIN_CLIP_SECONDS` with an f-string.
7. Create `Clip(id=uuid.uuid4(), video_id=video.id, name=name, start_seconds=body.start_seconds, end_seconds=end_seconds)` and `session.add` it.
8. `jobqueue.enqueue(session, "export_clip", {"clip_id": str(clip.id)})`.
9. `session.commit()`, then return `clip_to_out(clip)`.

Every error is an `HTTPException` with the status and the `detail` text given above, exactly.

**`GET ""`: `list_clips(video_id, limit, offset, session) -> ClipList`**. Query parameters: `video_id: uuid.UUID | None = Query(default=None)`, `limit: int = Query(default=50, ge=1, le=200)`, `offset: int = Query(default=0, ge=0)`. It returns `ClipList(items=..., total=...)`: the clips ordered by `Clip.created_at` descending and then `Clip.id` ascending, cut to `limit` and `offset`; `total` is the number of all clips that match. When `video_id` is given, both the list and the total cover only the clips with that `video_id`. An unknown `video_id` is not an error: it gives an empty list and a total of 0.

**`GET "/{clip_id}"`: `get_clip(clip_id: uuid.UUID, session) -> ClipOut`**: returns `clip_to_out(get_clip_or_404(session, clip_id))`.

### Change `backend/app/main.py`
Two lines, nothing else:

1. After the line `from app import health`, add `from app.clips import router as clips_router`.
2. After the line `app.include_router(delivery_router)`, add `app.include_router(clips_router)`.

### Create `backend/tests/test_clips_api.py`
Exactly this content:

```python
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
```

## Examples
Request: `POST /api/clips` with the body `{"video_id": "8f0e...", "name": " First steps ", "start_seconds": 25, "end_seconds": 30.04}` for a ready video that is 30 seconds long.

Answer: 201 and

```json
{"id": "5c1d...", "video_id": "8f0e...", "name": "First steps", "start_seconds": 25.0, "end_seconds": 30.0, "status": "processing", "duration_seconds": null, "width": null, "height": null, "size_bytes": null, "error": null, "created_at": "2026-11-28T07:30:00Z", "file_url": null}
```

and the `jobs` table has one new row with the kind `export_clip` and the payload `{"clip_id": "5c1d..."}`.

## Constraints
- Python 3.13, FastAPI 0.165, SQLAlchemy 2.1, pydantic 2. No new dependencies.
- New lines you write are at most 110 characters long. The files this spec gives complete contain a few longer lines; keep those as given.
- Do not create or change any file other than the four named above and your report. In particular do not change `backend/app/videos.py`, `backend/app/models.py`, `backend/app/processing.py` or `backend/app/worker.py`.
- No route to change or delete a clip.

## Settings
- runMinutes: 9
- reason: this machine has no dispatcher, so the supervisor starts the coder in the foreground, and its tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order. Do not run the whole test suite; the supervisor does that.

- `docker compose build backend`: exit code 0.
- `docker compose run --rm backend pytest -q tests/test_clips_api.py tests/test_documentation.py`: exit code 0, and the last line of the output contains `47 passed`. (Before this task `tests/test_clips_api.py` does not exist.)
