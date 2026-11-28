# 015: List and read videos

## Goal
Two read-only routes make the library visible: `GET /api/videos` lists the videos, newest first, a page at a time, and `GET /api/videos/{id}` returns one. Both return videos in the JSON shape already defined in `backend/app/schemas.py`. The library page will be built on these.

## Context
- Nothing is installed on the host. Python runs only in containers. Do not run `pip`, `python` or `node` on the host.
- `backend/app/videos.py` already has `router` (prefix `/api/videos`), `get_video_or_404(session, video_id)` and the upload routes. You add two routes and change nothing that exists, apart from import lines.
- `backend/app/schemas.py` has `VideoOut` and `video_to_out(video)`, which turns a `Video` row into the API shape. Use it for every video you return.
- The list shows every video whatever its status (`uploading`, `processing`, `ready`, `failed`).
- The test file below is given complete. It is the definition of done. Do not change it.

## Files
Use LF line endings and no byte-order mark in every file. Create and edit files with your file tool. If your file tool fails, you may write a file through the shell, but then check that it has LF line endings, no byte-order mark and only ASCII characters. Do not use git to restore or change files.

### Change `backend/app/schemas.py`
Add one class, directly before `class UploadStarted`:

```python
class VideoList(BaseModel):
    items: list[VideoOut]
    total: int
```

Change nothing else in this file.

### Change `backend/app/videos.py`
Add two routes at the end of the file, both plain `def`, and the imports they need (`Query` from `fastapi`; `func` and `select` from `sqlalchemy`; `VideoList` from `app.schemas`).

**1. The list route:**

```python
@router.get("")
def list_videos(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
) -> VideoList:
```

- `total`: the number of rows in `videos`, counted in the database (`select(func.count()).select_from(Video)`), not by loading the rows.
- `items`: the videos ordered by `created_at` descending and then `id` ascending, with `.limit(limit).offset(offset)` applied in the query.
- Returns `VideoList(items=[video_to_out(v) for v in ...], total=total)`. `total` is the count of all videos, not of the page.

**2. The read route:**

```python
@router.get("/{video_id}")
def get_video(video_id: uuid.UUID, session: Session = Depends(get_session)) -> VideoOut:
```

- Returns `video_to_out(get_video_or_404(session, video_id))`.

### Create `backend/tests/test_library_api.py`
Exactly:

```python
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
```

## Examples
With three videos in the library:

```
GET /api/videos?limit=2
200
{"items": [<newest video>, <second newest video>], "total": 3}

GET /api/videos?limit=2&offset=2
200
{"items": [<oldest video>], "total": 3}

GET /api/videos?limit=0
422
```

One video that is ready:

```
GET /api/videos/7c1e...
200
{"id": "7c1e...", "filename": "clip-2.mov", "status": "ready", "size_bytes": 1002, "duration_seconds": 12.5, "width": 1080, "height": 1920, "recorded_at": "2026-06-30T09:15:00Z", "created_at": "2026-07-01T12:02:00Z", "error": null, "thumbnail_url": "/api/videos/7c1e.../thumbnail", "preview_url": "/api/videos/7c1e.../preview"}
```

## Constraints
- Python 3.13. No new dependency; do not change `backend/requirements.in` or `backend/requirements.txt`.
- Do not change the existing routes or helpers in `videos.py`, or `VideoOut`, `VideoCreate`, `UploadStarted` and `video_to_out` in `schemas.py`.
- Do not add the thumbnail or preview routes; they are a later task.
- Type hints on every function you write. No comments that restate the code.
- Do not change the test file after creating it. If you believe a test is wrong, say so in your report and stop.
- Do not create or change any file other than the three named above and your report. In particular do not change other tests, `backend/tests/conftest.py`, migrations, `compose.yaml`, `frontend/`, `README.md`, `AGENTS.md`, `.vscode/tasks.json` or anything under `agent/` except your report.

## Settings
- runMinutes: 9
- reason: the dispatch skill requires the coder to run in the foreground, and the supervisor's tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order. Other containers of this project may already be running; leave them as they are and do not run `docker compose down`.

- `docker compose build backend`: exit code 0.
- `docker compose run --rm backend pytest -q`: exit code 0, and the last line of output starts with `72 passed`. (Before this task it reports 61 passed.)
- `docker compose exec -T db psql -U moments -d moments -Atc "select count(*) from videos"`: prints `0`.
