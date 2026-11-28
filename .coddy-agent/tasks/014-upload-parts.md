# 014: Send the parts of an upload, complete it, or cancel it

## Goal
Three more routes finish the upload API. The browser sends each part of the file, then asks the backend to complete the upload; the backend checks that every part arrived, joins them in the object store, marks the video as `processing` and queues its processing job. An upload that is not finished can be cancelled.

## Context
- Nothing is installed on the host. Python runs only in containers. Do not run `pip`, `python` or `node` on the host.
- `backend/app/videos.py` already has `router`, the route `POST /api/videos` and these helpers, which you use and do not change: `part_count(size_bytes, part_size)`, `expected_part_length(size_bytes, part_size, part_number)`, `get_video_or_404(session, video_id)`.
- A `Video` row in status `"uploading"` has `original_key` (the object key), `upload_id` (the object store's multipart upload id), `size_bytes` and `part_size`. Part numbers start at 1. Every part except the last is exactly `part_size` bytes; the last is whatever remains.
- The object store calls (`client = get_s3_client()`, `bucket = get_settings().s3_bucket`):
  - store a part: `client.upload_part(Bucket=bucket, Key=key, UploadId=upload_id, PartNumber=n, Body=data)`. Sending the same part number again replaces it.
  - list stored parts: `client.get_paginator("list_parts").paginate(Bucket=bucket, Key=key, UploadId=upload_id)` yields pages; each page has a list under `"Parts"` (the key can be missing) whose items have `"PartNumber"`, `"Size"` and `"ETag"`.
  - join the parts: `client.complete_multipart_upload(Bucket=bucket, Key=key, UploadId=upload_id, MultipartUpload={"Parts": [{"PartNumber": 1, "ETag": "..."}, ...]})`, with the parts in ascending order.
  - throw an unfinished upload away: `client.abort_multipart_upload(Bucket=bucket, Key=key, UploadId=upload_id)`. If the store no longer knows the upload it raises `botocore.exceptions.ClientError` with `exc.response["Error"]["Code"] == "NoSuchUpload"`.
- Queueing a job: `jobqueue.enqueue(session, "process_video", {"video_id": str(video.id)})` from `backend/app/jobqueue.py`. It does not commit; commit once, after changing the video, so both are saved together.
- The backend must never read more than one part into memory. That is why the part route checks the `Content-Length` header before it reads the body.
- The part route is the only `async def` route in the app, because it has to read the raw request body. It must not call the database or the object store directly from the event loop: it hands that work to a plain function through `run_in_threadpool` (from `fastapi.concurrency`).
- The test file below is given complete. It replaces the existing one and is the definition of done. Do not change it.

## Files
Use LF line endings and no byte-order mark in every file. Create and edit files with your file tool, not with shell commands. Use only ASCII characters.

### Change `backend/app/videos.py`
Keep everything that is there. Add the following, and the imports they need (`Request` and `Response` from `fastapi`, `run_in_threadpool` from `fastapi.concurrency`, `ClientError` from `botocore.exceptions`, `jobqueue` from `app`, `get_session_factory` from `app.db`, `VideoOut` from `app.schemas`).

**1. `store_part(video_id: uuid.UUID, part_number: int, body: bytes) -> None`**, a plain function. It opens its own session with `with get_session_factory()() as session:` and, in this order:
- gets the video with `get_video_or_404`;
- if `video.status != "uploading"`: `raise HTTPException(status_code=409, detail="upload is already finished")`;
- if `part_number` is not between 1 and `part_count(video.size_bytes, video.part_size)`: `raise HTTPException(status_code=400, detail="part number is out of range")`;
- if `len(body)` differs from `expected_part_length(...)`: `raise HTTPException(status_code=400, detail=f"part {part_number} must be exactly {expected} bytes")`;
- stores the part in the object store.

**2. The part route:**

```python
@router.put("/{video_id}/parts/{part_number}", status_code=204)
async def put_part(video_id: uuid.UUID, part_number: int, request: Request) -> Response:
```

In this order:
- reads the header: `declared = request.headers.get("content-length", "")`. If `declared.isdigit()` is false: `raise HTTPException(status_code=411, detail="Content-Length is required")`;
- if `int(declared) > get_settings().upload_part_size_bytes`: `raise HTTPException(status_code=413, detail="part is larger than the part size")`. This happens before the body is read;
- `body = await request.body()`;
- `await run_in_threadpool(store_part, video_id, part_number, body)`;
- returns `Response(status_code=204)`.

**3. `stored_parts(video: Video) -> dict[int, tuple[int, str]]`**, a plain function: lists the parts the object store holds for the video's upload and returns a dictionary from part number to `(size, etag)`.

**4. The complete route**, a plain `def`:

```python
@router.post("/{video_id}/complete")
def complete_upload(video_id: uuid.UUID, session: Session = Depends(get_session)) -> VideoOut:
```

In this order:
- gets the video with `get_video_or_404`; if its status is not `"uploading"`: 409 with `detail="upload is already finished"`;
- `stored = stored_parts(video)`;
- builds `missing`: the ascending list of part numbers from 1 to the part count that are not in `stored` or whose stored size differs from `expected_part_length(...)`;
- if `missing` is not empty: `raise HTTPException(status_code=409, detail={"message": "upload is incomplete", "missing_parts": missing})`;
- joins the parts in the object store, using the ETags from `stored`;
- sets `video.status = "processing"` and `video.upload_id = None`, queues the `process_video` job, commits;
- returns `video_to_out(video)`.

**5. The cancel route**, a plain `def`:

```python
@router.delete("/{video_id}", status_code=204)
def cancel_upload(video_id: uuid.UUID, session: Session = Depends(get_session)) -> Response:
```

In this order:
- gets the video with `get_video_or_404`; if its status is not `"uploading"`: `raise HTTPException(status_code=409, detail="only an unfinished upload can be cancelled")`. A finished original is never deleted;
- aborts the multipart upload; a `ClientError` whose code is `"NoSuchUpload"` is ignored, any other error is raised again;
- deletes the row (`session.delete(video)`), commits, returns `Response(status_code=204)`.

### Replace `backend/tests/test_upload_api.py`
The first five tests are the ones already there. The whole file must be exactly:

```python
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
```

## Examples
A file of 12 MiB with a part size of 5 MiB has 3 parts of 5242880, 5242880 and 2097152 bytes.

```
PUT /api/videos/<id>/parts/1     body: 5242880 bytes     -> 204
PUT /api/videos/<id>/parts/3     body: 5 bytes           -> 400 {"detail": "part 3 must be exactly 2097152 bytes"}
POST /api/videos/<id>/complete                           -> 409 {"detail": {"message": "upload is incomplete", "missing_parts": [2, 3]}}
PUT /api/videos/<id>/parts/2, then parts/3 with the right bodies -> 204, 204
POST /api/videos/<id>/complete                           -> 200 {"id": "<id>", "status": "processing", ...}
POST /api/videos/<id>/complete   (again)                 -> 409 {"detail": "upload is already finished"}
DELETE /api/videos/<id>                                  -> 409 {"detail": "only an unfinished upload can be cancelled"}
```

## Constraints
- Python 3.13. No new dependency; do not change `backend/requirements.in` or `backend/requirements.txt`.
- Do not change the existing helpers or the existing `create_video` route. Do not add routes for listing or reading videos; that is the next task.
- Type hints on every function you write. No comments that restate the code.
- Do not change the test file after replacing it. If you believe a test is wrong, say so in your report and stop.
- If a shell edit damages a file, repair it with your file tool. Do not use git to restore files.
- Do not create or change any file other than the two named above and your report. In particular do not change `backend/app/schemas.py`, `backend/app/jobqueue.py`, `backend/tests/conftest.py`, other tests, migrations, `compose.yaml`, `frontend/`, `README.md`, `AGENTS.md`, `.vscode/tasks.json` or anything under `agent/` except your report.

## Settings
- runMinutes: 9
- reason: the dispatch skill requires the coder to run in the foreground, and the supervisor's tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order. Other containers of this project may already be running; leave them as they are and do not run `docker compose down`.

- `docker compose build backend`: exit code 0.
- `docker compose run --rm backend pytest -q`: exit code 0, and the last line of output starts with `61 passed`. (Before this task it reports 54 passed.)
- `docker compose exec -T db psql -U moments -d moments -Atc "select count(*) from videos"`: prints `0`.
