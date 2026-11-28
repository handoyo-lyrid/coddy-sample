# 028: Document the media functions and the test setup

## Goal
The last two backend files without complete documentation get it: `backend/app/media.py` and `backend/tests/conftest.py`. The documentation test then covers every backend file and loses its list of exceptions. The code of the two files does not change: after this task everything behaves exactly as before.

## Context
- Whoever continues this project has only what is on the page. A docstring says what the thing is for and, where the code alone does not show it, why it is the way it is. The facts and reasons for each item are given below; put them into the documentation in your own plain words.
- Follow "Documentation style" in the coder guide and imitate `backend/app/videos.py`: a module docstring as the very first statement of the file; one summary sentence in the imperative per function, then more sentences only where there is something to add; one `Raises ...` sentence per error; no `Args:` or `Returns:` headings.
- **Only docstrings and comments may be added** to `media.py` and `conftest.py`. Do not change, add, remove, rename or reorder any code, import or blank line between statements. The supervisor compares the code with all documentation removed, before and after; any difference fails the task.
- The second half of `media.py` (from `TranscodeError` to `make_preview`) already has docstrings. Leave those as they are.
- `conftest.py` starts with `import os` and two lines that set environment variables, under a comment that says they must stay above every other import. A module docstring is not an import: put it on the very first line of the file, above `import os`. Do not move anything else. `require_test_targets` and `clean_library` already have docstrings; leave them.

## Files

### Change `backend/app/media.py`

| Where | What to add |
|---|---|
| Module | Docstring: reads the facts about a video with ffprobe and makes its thumbnail and its preview with ffmpeg. The source is always a path or a URL that ffmpeg reads by itself, so a video is never loaded into this program's memory. |
| `HDR_TRANSFERS` | A `#` comment on the line above: the transfer characteristics that mean HDR. `smpte2084` is PQ, used by HDR10 and Dolby Vision; `arib-std-b67` is HLG, which phones record. |
| class `MediaError` | Docstring: raised when a file is not a usable video: ffprobe cannot read it, or it has no video stream or no duration. Trying again cannot help, so the worker does not retry a job that fails with it. |
| class `MediaInfo` | Docstring: what probing found out about a video. `width` and `height` are the picture as it is shown, with the rotation already applied. `rotation` is the rotation the file asks for, in degrees from 0 to 359. `video_codec` is ffprobe's name for the codec, such as `h264` or `hevc`. `frame_rate` is the average number of frames per second, or None when it is not known. `recorded_at` is the creation time from the file's metadata, or None when it has none. |
| `_number` | Docstring: convert a value from ffprobe, which writes numbers as text such as `"3.000000"`, to a float. Return None when it is missing or not a number. |
| `_frame_rate` | Docstring: convert a frame rate that ffprobe writes as a fraction, such as `"30000/1001"`, to frames per second. Return None when it is missing, not a fraction, or zero. |
| `_rotation` | Docstring: return the rotation of the video stream in degrees, from 0 to 359. Newer files carry it in the stream's side data and older ones in a `rotate` tag; the side data wins. Return 0 when neither says anything usable. |
| `_recorded_at` | Docstring: return the recording time from the container's tags: `creation_time`, or Apple's `com.apple.quicktime.creationdate`. A time without a zone is taken as UTC. Return None when no tag has a time that can be read. |
| `probe` | Docstring: read the facts about the video at `source`, a path or a URL, with ffprobe. It uses the first video stream that is not a cover picture. Raises `MediaError` when ffprobe fails or runs longer than 120 seconds, and when the file has no video stream or no duration. |
| `FFMPEG` | A `#` comment on the line above: the start of every ffmpeg command: never read from the keyboard, print only errors, overwrite the output file. |
| `TONE_MAP` | A `#` comment on the line above: the filters that turn HDR into standard colour (BT.709). Without them an HDR video looks grey and washed out in a browser. |
| `THUMBNAIL_LONG_SIDE` and `PREVIEW_LONG_SIDE` | One `#` comment above the two lines: the longer side of the thumbnail and of the preview, in pixels. A smaller original is not enlarged. |
| `PREVIEW_MAX_FRAME_RATE` | A `#` comment on the line above: the preview has a constant frame rate of at most this many frames per second. |

### Change `backend/tests/conftest.py`

| Where | What the docstring must say |
|---|---|
| Module (first line of the file, above `import os`) | The setup all backend tests share: their own database and bucket, the migrations, and emptying the library between tests. |
| fixture `test_database` | Create the tests' database if it does not exist, once per test run. It connects to the maintenance database `postgres` in autocommit mode, because `CREATE DATABASE` cannot run inside a transaction. |
| fixture `apply_migrations` | Bring the tests' database to the newest migration, once per test run. |
| fixture `prepare_storage` | Create the tests' bucket if it does not exist, once per test run. |
| `_empty_library` | Delete every job, every video, every stored object and every unfinished upload in the tests' database and bucket. It first makes sure the settings point at the tests' database and bucket and raises `RuntimeError` otherwise, so it can never delete the application's data. |

### Replace `backend/tests/test_documentation.py`
The set of files to skip is gone. The whole file must be exactly:

```python
"""Checks that the backend code is documented: every module, class and function has a docstring."""

import ast
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent


def checked_files() -> list[str]:
    """Return the files that must be documented, as paths relative to the backend folder.

    These are every module of the application that is not empty, and the two helper modules of the
    tests. Test files themselves are not checked: a test's name says what it tests.
    """
    app_files = sorted((BACKEND_DIR / "app").glob("*.py"))
    names = [f"app/{path.name}" for path in app_files if path.stat().st_size > 0]
    return names + ["tests/clips.py", "tests/conftest.py"]


def undocumented(name: str) -> list[str]:
    """Return one line for the module and for each class and function in the file without a docstring."""
    tree = ast.parse((BACKEND_DIR / name).read_text(encoding="utf-8"))
    missing = []
    if ast.get_docstring(tree) is None:
        missing.append(f"{name}: the module itself")
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if ast.get_docstring(node) is None:
            missing.append(f"{name}:{node.lineno}: {node.name}")
    return missing


@pytest.mark.parametrize("name", checked_files())
def test_every_module_class_and_function_has_a_docstring(name: str) -> None:
    assert undocumented(name) == []


def test_the_check_looks_at_the_application() -> None:
    """Guard against the check passing because it looked in the wrong folder."""
    files = checked_files()
    assert "app/main.py" in files
    assert "app/worker.py" in files
    assert len(files) >= 15
```

## Constraints
- Python 3.13. No new dependencies.
- New lines are at most 110 characters long. Leave existing longer code lines as they are.
- Do not create or change any file other than the three named above and your report.
- Do not copy any value from `.env.example` into a docstring.

## Settings
- runMinutes: 9
- reason: this machine has no dispatcher, so the supervisor starts the coder in the foreground, and its tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order.

- `docker compose build backend`: exit code 0.
- `docker compose run --rm backend pytest -q tests/test_documentation.py`: exit code 0, and the last line of the output contains `16 passed`. (With the new test file in place and the two files not yet documented, it reports 2 failed.)
- `docker compose run --rm backend pytest -q`: exit code 0, and the last line of the output contains `130 passed`. (Before this task it reports `128 passed`.)
- `git grep --no-index -c "NOT_YET_DOCUMENTED" -- backend/tests/test_documentation.py`: prints nothing, exit code 1.
