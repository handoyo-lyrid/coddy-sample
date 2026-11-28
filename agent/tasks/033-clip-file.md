# 033: Serve and download an exported clip

## Goal
A route `GET /api/clips/{clip_id}/file` that sends the exported MP4 of a ready clip. A browser can play it (byte ranges work, so it can jump to any position), and with `download=true` the answer tells the browser to save it under the clip's name. This is what "exported clips can be downloaded" means for a person. The task adds the route and two small helpers to `backend/app/clips.py`, and their tests.

## Context
- `backend/app/delivery.py` already serves thumbnails and previews. Its function `stream_object(key, media_type, range_header)` does all the work: it streams an object from the storage in chunks, answers a `Range` header with 206 or 416, and raises `HTTPException` 404 with the detail `file not found` when the object is missing. Read `get_preview` in that file: the new route is built the same way. You do not change `delivery.py`.
- A ready clip has its file's object key in `clip.export_key`.
- A download needs a file name. A clip's name is whatever a person typed, in any language, so it is turned into a file name in two ways and both go into the `Content-Disposition` header, as the web standard (RFC 6266) describes: `filename="..."` in plain ASCII for old clients, and `filename*=UTF-8''...` percent-encoded for all others.

## Files

### Change `backend/app/clips.py`
Add to the imports: `from urllib.parse import quote`; `Header` in the `from fastapi import ...` line; `from fastapi.responses import StreamingResponse`; `from app.delivery import stream_object`.

Add two constants under `MIN_CLIP_SECONDS`, each with a `#` comment on the line above:

```python
MAX_FILE_NAME_LENGTH = 100
FORBIDDEN_IN_FILE_NAMES = '\\/:*?"<>|'
```

- `MAX_FILE_NAME_LENGTH`: a download's file name is cut to this many characters before `.mp4` is added.
- `FORBIDDEN_IN_FILE_NAMES`: characters that Windows, macOS or Linux refuse in a file name. (The string holds nine characters: backslash, slash, colon, star, question mark, double quote, less-than, greater-than, bar.)

Add these three functions at the end of the file, after `get_clip`.

**`ascii_file_name(name: str) -> str`**: a file name every client can take. Steps:

1. Go through `name` character by character. Keep a character when it is ASCII and is a letter, a digit, a space, `-`, `_` or `.` (`ch.isascii() and (ch.isalnum() or ch in " -_.")`). Replace every other character with `_`.
2. Remove spaces and dots from both ends: `.strip(" .")`.
3. If nothing is left, use `clip`.
4. Cut to the first `MAX_FILE_NAME_LENGTH` characters and add `.mp4`.

**`utf8_file_name(name: str) -> str`**: the name with the letters of every language kept, percent-encoded. Steps:

1. Go through `name` character by character. Keep a character when `ch.isprintable()` is true and it is not in `FORBIDDEN_IN_FILE_NAMES`. Drop every other character (do not replace it).
2. Remove spaces and dots from both ends: `.strip(" .")`.
3. If nothing is left, use `clip`.
4. Cut to the first `MAX_FILE_NAME_LENGTH` characters and add `.mp4`.
5. Return `quote(result, safe="")`.

Examples for both:

| `name` | `ascii_file_name` | `utf8_file_name` |
|---|---|---|
| `First steps` | `First steps.mp4` | `First%20steps.mp4` |
| `Ni\u00f1os` (the escape stands for the letter n with a tilde) | `Ni_os.mp4` | `Ni%C3%B1os.mp4` |
| `a/b\c:d*e?f"g<h>i\|j` | `a_b_c_d_e_f_g_h_i_j.mp4` | `abcdefghij.mp4` |
| `...` | `clip.mp4` | `clip.mp4` |

**The route:**

```python
@router.get("/{clip_id}/file")
def get_clip_file(
    clip_id: uuid.UUID,
    download: bool = Query(default=False),
    range_header: str | None = Header(default=None, alias="Range"),
    session: Session = Depends(get_session),
) -> StreamingResponse:
```

Steps, in this order:

1. `clip = get_clip_or_404(session, clip_id)`.
2. If `clip.status` is not `"ready"`, or `clip.export_key` is empty or `None`: raise `HTTPException(status_code=404, detail="clip is not ready")`.
3. `response = stream_object(clip.export_key, "video/mp4", range_header)`.
4. If `download` is true, set the header `Content-Disposition` on the response to: the word `attachment`, a semicolon and a space, `filename="` + the ASCII name + `"`, a semicolon and a space, `filename*=UTF-8''` + the UTF-8 name. For a clip called `First steps` the header is exactly:

   ```
   attachment; filename="First steps.mp4"; filename*=UTF-8''First%20steps.mp4
   ```

   (After `UTF-8` come two single quotes, not one double quote.)
5. Return the response.

Without `download` the answer has no `Content-Disposition` header at all. The docstring of the route says what it serves, what `download=true` changes and why the name is given twice, and that it raises 404 for an unknown clip, for a clip that is not ready, and when the file is missing in the storage.

### Create `backend/tests/test_clip_file.py`
Exactly this content. It contains only ASCII characters; other letters are written as `\u` escapes, and they must stay that way.

```python
import uuid

import pytest
from fastapi.testclient import TestClient

from app.clips import ascii_file_name, utf8_file_name
from app.config import get_settings
from app.db import get_session_factory
from app.main import app
from app.models import Clip, Video
from app.storage import get_s3_client

pytestmark = pytest.mark.usefixtures("clean_library")

client = TestClient(app)

# Stands in for an exported file. The route only passes bytes on, so they need not be a video.
CONTENT = bytes(range(256)) * 8


def add_clip(name: str = "First steps", status: str = "ready", stored: bool = True) -> str:
    """Store a clip row and, unless told otherwise, its file in the storage. Return the clip's id."""
    clip_id = uuid.uuid4()
    key = f"clips/{clip_id}.mp4"
    with get_session_factory()() as session:
        video = Video(filename="a.mov", size_bytes=1, original_key=f"originals/{clip_id}/original.mov", part_size=1)
        session.add(video)
        session.flush()
        session.add(
            Clip(
                id=clip_id,
                video_id=video.id,
                name=name,
                start_seconds=0.0,
                end_seconds=1.0,
                status=status,
                export_key=key if status == "ready" else None,
            )
        )
        session.commit()
    if stored:
        get_s3_client().put_object(Bucket=get_settings().s3_bucket, Key=key, Body=CONTENT, ContentType="video/mp4")
    return str(clip_id)


def test_the_file_of_a_ready_clip_is_served_whole() -> None:
    response = client.get(f"/api/clips/{add_clip()}/file")
    assert response.status_code == 200
    assert response.content == CONTENT
    assert response.headers["content-type"] == "video/mp4"
    assert response.headers["content-length"] == str(len(CONTENT))
    assert response.headers["accept-ranges"] == "bytes"
    assert "content-disposition" not in response.headers


def test_a_byte_range_of_the_file() -> None:
    response = client.get(f"/api/clips/{add_clip()}/file", headers={"Range": "bytes=100-199"})
    assert response.status_code == 206
    assert response.content == CONTENT[100:200]
    assert response.headers["content-range"] == f"bytes 100-199/{len(CONTENT)}"


def test_a_range_that_cannot_be_served() -> None:
    response = client.get(f"/api/clips/{add_clip()}/file", headers={"Range": f"bytes={len(CONTENT)}-"})
    assert response.status_code == 416


def test_a_download_is_an_attachment_named_after_the_clip() -> None:
    response = client.get(f"/api/clips/{add_clip()}/file", params={"download": "true"})
    assert response.status_code == 200
    assert response.content == CONTENT
    assert response.headers["content-disposition"] == (
        "attachment; filename=\"First steps.mp4\"; filename*=UTF-8''First%20steps.mp4"
    )


def test_a_download_name_is_safe_whatever_the_clip_is_called() -> None:
    clip_id = add_clip(name='Ni\u00f1os: "la playa" 1/2')
    response = client.get(f"/api/clips/{clip_id}/file", params={"download": "true"})
    assert response.headers["content-disposition"] == (
        "attachment; filename=\"Ni_os_ _la playa_ 1_2.mp4\"; filename*=UTF-8''Ni%C3%B1os%20la%20playa%2012.mp4"
    )


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("First steps", "First steps.mp4"),
        ("day-1_take.2", "day-1_take.2.mp4"),
        ("Ni\u00f1os", "Ni_os.mp4"),
        ('a/b\\c:d*e?f"g<h>i|j', "a_b_c_d_e_f_g_h_i_j.mp4"),
        ("  . trimmed . ", "trimmed.mp4"),
        ("\u6d77", "_.mp4"),
        ("...", "clip.mp4"),
        ("x" * 150, "x" * 100 + ".mp4"),
    ],
)
def test_the_plain_file_name(name: str, expected: str) -> None:
    assert ascii_file_name(name) == expected


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("First steps", "First%20steps.mp4"),
        ("Ni\u00f1os", "Ni%C3%B1os.mp4"),
        ('a/b\\c:d*e?f"g<h>i|j', "abcdefghij.mp4"),
        ("line\nbreak", "linebreak.mp4"),
        ("\u6d77", "%E6%B5%B7.mp4"),
        ('?"*', "clip.mp4"),
        ("x" * 150, "x" * 100 + ".mp4"),
    ],
)
def test_the_file_name_for_clients_that_understand_utf8(name: str, expected: str) -> None:
    assert utf8_file_name(name) == expected


@pytest.mark.parametrize("status", ["processing", "failed"])
def test_the_file_of_a_clip_that_is_not_ready_is_not_found(status: str) -> None:
    response = client.get(f"/api/clips/{add_clip(status=status, stored=False)}/file")
    assert response.status_code == 404
    assert response.json() == {"detail": "clip is not ready"}


def test_the_file_of_an_unknown_clip_is_not_found() -> None:
    response = client.get(f"/api/clips/{uuid.uuid4()}/file")
    assert response.status_code == 404
    assert response.json() == {"detail": "clip not found"}


def test_a_file_that_is_missing_in_the_storage_is_not_found() -> None:
    response = client.get(f"/api/clips/{add_clip(stored=False)}/file")
    assert response.status_code == 404
    assert response.json() == {"detail": "file not found"}
```

## Constraints
- Python 3.13, FastAPI 0.165. No new dependencies; `urllib.parse` is part of Python.
- ASCII characters only in `clips.py`, also in comments and docstrings.
- New lines you write are at most 110 characters long. The test file this spec gives complete contains a few longer lines; keep those as given.
- Do not create or change any file other than the two named above and your report. In particular do not change `backend/app/delivery.py` or `backend/tests/test_clips_api.py`.
- Do not change the three routes that are already in `clips.py`.

## Settings
- runMinutes: 9
- reason: this machine has no dispatcher, so the supervisor starts the coder in the foreground, and its tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order. Do not run the whole test suite; the supervisor does that.

- `docker compose build backend`: exit code 0.
- `docker compose run --rm backend pytest -q tests/test_clip_file.py tests/test_clips_api.py tests/test_documentation.py`: exit code 0, and the last line of the output contains `71 passed`. (Before this task `tests/test_clip_file.py` does not exist.)
