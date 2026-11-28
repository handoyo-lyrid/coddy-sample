# 013: Start an upload

## Goal
`POST /api/videos` registers a video that is about to be uploaded: it creates the `videos` row, opens a multipart upload in the object store, and tells the client how to cut the file into parts. This task also fixes the JSON shape of a video for the whole API. Sending the parts and finishing the upload is the next task.

## Context
- Nothing is installed on the host. Python runs only in containers. Do not run `pip`, `python` or `node` on the host.
- How uploads work in this app: the browser cuts a file into parts of a fixed size and sends them one by one; the backend stores each as one part of an S3 "multipart upload" and completes it at the end. So the backend never holds a whole file in memory. This task only opens the multipart upload.
- Existing code you use:
  - `backend/app/models.py`: the `Video` model. A new `Video` gets `status` `"uploading"` from the database default.
  - `backend/app/db.py`: `get_session` (a FastAPI dependency that yields a session and does not commit).
  - `backend/app/storage.py`: `get_s3_client()` (a boto3 S3 client).
  - `backend/app/config.py`: `get_settings()`; the bucket name is `get_settings().s3_bucket`.
- The S3 call that opens a multipart upload: `get_s3_client().create_multipart_upload(Bucket=..., Key=..., ContentType=...)`. Its result is a dictionary; the id is `result["UploadId"]`.
- Object keys never contain the name a person gave the file. The key is `originals/<video id>/original.<extension>` when the file name ends in a dot followed by 1 to 8 letters or digits (lower-cased), and `originals/<video id>/original` otherwise.
- Read `get_settings().upload_part_size_bytes` at the time of each request, not at import time: the tests change it.
- `schemas.py`, the addition to `conftest.py` and the test file are given complete below. Do not change them.

## Files
Use LF line endings and no byte-order mark in every file. Create and edit files with your file tool, not with shell commands. Use only ASCII characters.

### Change `backend/app/config.py`
Add one field to `Settings`, after `s3_region`:

```python
    upload_part_size_bytes: int = 16 * 1024 * 1024
```

Change nothing else in this file.

### Create `backend/app/schemas.py`
Exactly:

```python
import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models import Video


class VideoCreate(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    size_bytes: int = Field(ge=1)
    content_type: str | None = Field(default=None, max_length=255)


class VideoOut(BaseModel):
    id: uuid.UUID
    filename: str
    status: str
    size_bytes: int
    duration_seconds: float | None
    width: int | None
    height: int | None
    recorded_at: datetime | None
    created_at: datetime
    error: str | None
    thumbnail_url: str | None
    preview_url: str | None


class UploadStarted(BaseModel):
    video: VideoOut
    part_size: int
    part_count: int


def video_to_out(video: Video) -> VideoOut:
    ready = video.status == "ready"
    return VideoOut(
        id=video.id,
        filename=video.filename,
        status=video.status,
        size_bytes=video.size_bytes,
        duration_seconds=video.duration_seconds,
        width=video.width,
        height=video.height,
        recorded_at=video.recorded_at,
        created_at=video.created_at,
        error=video.error,
        thumbnail_url=f"/api/videos/{video.id}/thumbnail" if ready and video.thumbnail_key else None,
        preview_url=f"/api/videos/{video.id}/preview" if ready and video.preview_key else None,
    )
```

### Create `backend/app/videos.py`
Module-level names:

- `MAX_PARTS = 10000`
- `router = APIRouter(prefix="/api/videos")`

Helper functions, with exactly these names and signatures (the next task uses them too):

- `part_count(size_bytes: int, part_size: int) -> int`: the number of parts, which is `size_bytes` divided by `part_size` rounded up. Use integer arithmetic: `(size_bytes + part_size - 1) // part_size`.
- `expected_part_length(size_bytes: int, part_size: int, part_number: int) -> int`: `part_size` for every part before the last one; for the last part, `size_bytes - part_size * (part_number - 1)`. Part numbers start at 1.
- `display_name(filename: str) -> str`: the text after the last `/` or `\` in `filename`, with surrounding whitespace removed. It can be empty.
- `original_key(video_id: uuid.UUID, filename: str) -> str`: the object key described under Context. The extension is the text after the last `.` in `filename`, lower-cased; it counts only if it fully matches `[a-z0-9]{1,8}`.
- `get_video_or_404(session: Session, video_id: uuid.UUID) -> Video`: `session.get(Video, video_id)`; if that is `None`, `raise HTTPException(status_code=404, detail="video not found")`.

One route, a plain `def` (not `async def`):

```python
@router.post("", status_code=201)
def create_video(body: VideoCreate, session: Session = Depends(get_session)) -> UploadStarted:
```

It does this, in order:
1. `filename = display_name(body.filename)`. If it is empty: `raise HTTPException(status_code=422, detail="filename is empty")`.
2. `part_size = get_settings().upload_part_size_bytes` and `count = part_count(body.size_bytes, part_size)`. If `count > MAX_PARTS`: `raise HTTPException(status_code=413, detail="file is too large")`.
3. Makes the id with `uuid.uuid4()` and the key with `original_key(video_id, filename)`.
4. Opens the multipart upload with `ContentType=body.content_type or "application/octet-stream"`.
5. Adds a `Video` with `id`, `filename` (the display name), `content_type`, `size_bytes`, `original_key`, `upload_id` and `part_size`, and commits.
6. Returns `UploadStarted(video=video_to_out(video), part_size=part_size, part_count=count)`.

### Change `backend/app/main.py`
- Add the import `from app.videos import router as videos_router`.
- Directly after the line `app = FastAPI(title="Moments", lifespan=lifespan)` add `app.include_router(videos_router)`.
- Change nothing else.

### Replace `backend/tests/conftest.py`
It keeps the two existing fixtures and gains a third, `clean_library`, that tests ask for when they write videos, jobs or objects. The whole file must be exactly:

```python
from collections.abc import Iterator

import pytest
import sqlalchemy
from alembic import command
from alembic.config import Config

from app.config import get_settings
from app.db import get_engine
from app.storage import ensure_bucket, get_s3_client


@pytest.fixture(scope="session", autouse=True)
def apply_migrations() -> None:
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture(scope="session", autouse=True)
def prepare_storage() -> None:
    ensure_bucket()


def _empty_library() -> None:
    with get_engine().begin() as connection:
        connection.execute(sqlalchemy.text("DELETE FROM jobs"))
        connection.execute(sqlalchemy.text("DELETE FROM videos"))
    client = get_s3_client()
    bucket = get_settings().s3_bucket
    for page in client.get_paginator("list_objects_v2").paginate(Bucket=bucket):
        for item in page.get("Contents", []):
            client.delete_object(Bucket=bucket, Key=item["Key"])
    for upload in client.list_multipart_uploads(Bucket=bucket).get("Uploads", []):
        client.abort_multipart_upload(Bucket=bucket, Key=upload["Key"], UploadId=upload["UploadId"])


@pytest.fixture
def clean_library() -> Iterator[None]:
    """Start and end a test with no videos, no jobs and an empty bucket."""
    _empty_library()
    yield
    _empty_library()
```

### Create `backend/tests/test_upload_api.py`
Exactly:

```python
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
```

## Examples
Request:

```
POST /api/videos
{"filename": "C:\\Users\\me\\Videos\\clip.mp4", "size_bytes": 40000000, "content_type": "video/mp4"}
```

Response, with the default part size of 16777216 bytes:

```
201
{"video": {"id": "5f0c...", "filename": "clip.mp4", "status": "uploading", "size_bytes": 40000000, "duration_seconds": null, "width": null, "height": null, "recorded_at": null, "created_at": "2026-11-28T04:00:00.000000Z", "error": null, "thumbnail_url": null, "preview_url": null}, "part_size": 16777216, "part_count": 3}
```

The row's `original_key` is `originals/5f0c.../original.mp4`. Part 3 will be 40000000 - 2 * 16777216 = 6445568 bytes.

## Constraints
- Python 3.13. No new dependency; do not change `backend/requirements.in` or `backend/requirements.txt`.
- Only the one route in this task. Do not add routes for parts, completing, cancelling, listing or reading videos.
- Type hints on every function you write. No comments that restate the code.
- Do not change `schemas.py`, `conftest.py` or the test file after creating them with the content above. If you believe a test is wrong, say so in your report and stop.
- Do not create or change any file other than the six named above and your report. In particular do not change `backend/app/models.py`, `backend/app/db.py`, `backend/app/storage.py`, other tests, migrations, `compose.yaml`, `frontend/`, `README.md`, `AGENTS.md`, `.vscode/tasks.json` or anything under `agent/` except your report.

## Settings
- runMinutes: 9
- reason: the dispatch skill requires the coder to run in the foreground, and the supervisor's tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order. Other containers of this project may already be running; leave them as they are and do not run `docker compose down`.

- `docker compose build backend`: exit code 0.
- `docker compose run --rm backend pytest -q`: exit code 0, and the last line of output starts with `54 passed`. (Before this task it reports 45 passed.)
- `docker compose exec -T db psql -U moments -d moments -Atc "select count(*) from videos"`: prints `0`. The tests clean up after themselves.
