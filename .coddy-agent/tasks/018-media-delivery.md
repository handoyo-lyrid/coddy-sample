# 018: Serve thumbnails and previews, with byte ranges

## Goal
`GET /api/videos/{id}/thumbnail` and `GET /api/videos/{id}/preview` send a ready video's thumbnail and preview from the object store to the browser. They stream in small chunks, and they answer byte-range requests, which a browser needs to seek in a video. With this task a person's browser can show and play what the library lists.

## Context
- Nothing is installed on the host. Python runs only in containers. Do not run `pip`, `python`, `node` or `ffmpeg` on the host.
- A `Video` row whose `status` is `"ready"` has `thumbnail_key` and `preview_key`: the keys of two objects in the bucket `get_settings().s3_bucket`.
- Existing code you use and do not change: `get_video_or_404(session, video_id)` in `backend/app/videos.py`; `get_session` in `backend/app/db.py`; `get_s3_client()` in `backend/app/storage.py`.
- Object store calls (`client = get_s3_client()`):
  - size of an object: `client.head_object(Bucket=bucket, Key=key)["ContentLength"]`. A missing object raises `botocore.exceptions.ClientError` with `exc.response["Error"]["Code"]` equal to `"404"` or `"NoSuchKey"`.
  - whole object: `client.get_object(Bucket=bucket, Key=key)["Body"]`; part of it: `client.get_object(Bucket=bucket, Key=key, Range="bytes=100-199")["Body"]`. The body is a `botocore.response.StreamingBody`: `body.iter_chunks(n)` yields pieces of at most `n` bytes, and `body.close()` must be called when done.
- Never read a whole object into memory. Return a `fastapi.responses.StreamingResponse` built on a generator that yields chunks.
- HTTP byte ranges, as far as this app supports them: the request header `Range: bytes=<start>-<end>` asks for the bytes from position `start` to position `end`, both included, counting from 0. `bytes=<start>-` means "from start to the end of the file". `bytes=-<n>` means "the last n bytes". The answer to a range request has status 206 and the header `Content-Range: bytes <start>-<end>/<size>`. If the range starts beyond the end of the file the answer is status 416 with `Content-Range: bytes */<size>`. A header that is malformed, or asks for several ranges, is ignored and the whole file is sent with status 200.
- The test file below is given complete. It is the definition of done. Do not change it.

## Files
Use LF line endings and no byte-order mark in every file. Create and edit files with your file tool. If your file tool fails, you may write a file through the shell, but then check that it has LF line endings, no byte-order mark and only ASCII characters. Do not use git to restore or change files.

### Create `backend/app/delivery.py`
Module-level: `CHUNK_BYTES = 256 * 1024` and `router = APIRouter(prefix="/api/videos")`.

**`parse_range(header: str | None, size: int) -> tuple[int, int] | None`** returns `(start, end)` with both positions included, or `None` when the whole file should be sent. Rules, in this order:
1. If `header` is `None` or empty: return `None`.
2. Match `header.strip()` against the regular expression `bytes=(\d*)-(\d*)` with `re.fullmatch`. If it does not match, or both groups are empty: return `None`.
3. "Cannot be served" below means: `raise HTTPException(status_code=416, detail="range cannot be served", headers={"Content-Range": f"bytes */{size}"})`.
4. If the first group is empty (the form `bytes=-<n>`): with `n` the second group as an integer, if `n == 0` or `size == 0` the range cannot be served; otherwise return `(max(size - n, 0), size - 1)`.
5. Otherwise `start` is the first group as an integer, and `end` is the second group as an integer, or `size - 1` when the second group is empty. Then `end = min(end, size - 1)`. If `start >= size` or `start > end` the range cannot be served. Otherwise return `(start, end)`.

**`chunks(body: StreamingBody) -> Iterator[bytes]`**: a generator that yields from `body.iter_chunks(CHUNK_BYTES)` and calls `body.close()` in a `finally` block.

**`stream_object(key: str, media_type: str, range_header: str | None) -> StreamingResponse`**, in this order:
1. Gets the object's size. If the object is missing: `raise HTTPException(status_code=404, detail="file not found")`. Any other `ClientError` is raised again.
2. Starts the response headers as `{"Accept-Ranges": "bytes", "Cache-Control": "private, max-age=3600"}`.
3. `byte_range = parse_range(range_header, size)`.
4. If `byte_range` is `None`: gets the whole object, adds `Content-Length: <size>`, and returns `StreamingResponse(chunks(body), status_code=200, media_type=media_type, headers=headers)`.
5. Otherwise: gets the object with `Range=f"bytes={start}-{end}"`, adds `Content-Length: <end - start + 1>` and `Content-Range: bytes <start>-<end>/<size>`, and returns the same kind of response with `status_code=206`.
Header values must be strings.

**Two routes**, both plain `def`:

```python
@router.get("/{video_id}/thumbnail")
def get_thumbnail(
    video_id: uuid.UUID,
    range_header: str | None = Header(default=None, alias="Range"),
    session: Session = Depends(get_session),
) -> StreamingResponse:
```

- Gets the video with `get_video_or_404`. If `video.status != "ready"` or `video.thumbnail_key` is empty: `raise HTTPException(status_code=404, detail="thumbnail is not ready")`.
- Returns `stream_object(video.thumbnail_key, "image/jpeg", range_header)`.

`get_preview` at `"/{video_id}/preview"` is the same with `preview_key`, the detail `"preview is not ready"` and the media type `"video/mp4"`.

### Change `backend/app/main.py`
- Add the import `from app.delivery import router as delivery_router`.
- Directly after the line `app.include_router(videos_router)` add `app.include_router(delivery_router)`.
- Change nothing else.

### Create `backend/tests/test_delivery.py`
Exactly:

```python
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
```

## Examples
For a preview of 300000 bytes:

| `Range` header | Status | `Content-Range` | Bytes sent |
|---|---|---|---|
| (none) | 200 | (none) | all 300000 |
| `bytes=100-199` | 206 | `bytes 100-199/300000` | 100 |
| `bytes=299990-` | 206 | `bytes 299990-299999/300000` | 10 |
| `bytes=-10` | 206 | `bytes 299990-299999/300000` | 10 |
| `bytes=299990-999999999` | 206 | `bytes 299990-299999/300000` | 10 |
| `bytes=-600000` | 206 | `bytes 0-299999/300000` | all 300000 |
| `bytes=300000-` | 416 | `bytes */300000` | none |
| `bytes=20-10` | 416 | `bytes */300000` | none |
| `bytes=-0` | 416 | `bytes */300000` | none |
| `bytes=abc`, `bytes=0-1,5-6`, `items=0-5`, `bytes=-` | 200 | (none) | all 300000 |

## Constraints
- Python 3.13. No new dependency; do not change `backend/requirements.in` or `backend/requirements.txt`.
- Do not change `videos.py`, `schemas.py`, `processing.py`, `worker.py`, `media.py`, `storage.py` or `db.py`.
- No route for the original file. Only the thumbnail and the preview are served.
- Type hints on every function you write. No comments that restate the code.
- Do not change the test file after creating it. If you believe a test is wrong, say so in your report and stop.
- Do not create or change any file other than the three named above and your report. In particular do not change other tests, `backend/tests/conftest.py`, `compose.yaml`, `frontend/`, `README.md`, `AGENTS.md`, `.vscode/tasks.json` or anything under `agent/` except your report.

## Settings
- runMinutes: 9
- reason: the dispatch skill requires the coder to run in the foreground, and the supervisor's tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order. Other containers of this project may already be running; leave them as they are and do not run `docker compose down`.

- `docker compose build backend`: exit code 0.
- `docker compose run --rm backend pytest -q`: exit code 0, and the last line of output starts with `111 passed`. (Before this task it reports 91 passed.) The run takes about two minutes; wait for it and do not start it twice.
