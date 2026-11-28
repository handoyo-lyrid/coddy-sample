# 010: ffmpeg in the backend image, and probing a video

## Goal
The backend image contains ffmpeg, and the backend has a function `probe()` that reads a video's duration, displayed size, rotation, codec, frame rate, recording time, and whether it has audio and HDR colour. Later tasks use it to fill in the library. The tests generate their own small clips with ffmpeg, including one that looks like phone footage.

## Context
- Nothing is installed on the host. Python and ffmpeg run only in containers. Do not run `pip`, `python`, `node` or `ffmpeg` on the host.
- `probe()` runs the `ffprobe` program (part of ffmpeg) and reads its JSON output. It must work for a local file path and for an `http://` URL alike, so it passes the source string to ffprobe unchanged and never opens the file itself.
- Phone footage is the normal case for this app: HEVC video, a rotation stored as metadata (the stored picture is sideways and a "display matrix" says how to turn it), a variable frame rate, and sometimes HDR colour.
- How ffprobe reports these things (checked with ffmpeg 7.1):
  - Rotation is in the video stream's `side_data_list`: a list of objects, one of which has a `"rotation"` key with a number such as `90` or `-90`. Older files have a string tag instead: `stream["tags"]["rotate"]`.
  - `width` and `height` of the stream are the stored size, before rotation.
  - The average frame rate is the string `avg_frame_rate`, for example `"30/1"` or `"2160/89"`. It can be `"0/0"`.
  - The recording time is in `format["tags"]`, under `creation_time` (for example `"2026-07-04T10:20:30.000000Z"`) or, in Apple files, `com.apple.quicktime.creationdate` (for example `"2026-07-04T12:20:30+0200"`). Tag names can differ in upper and lower case.
  - HDR video has `color_transfer` equal to `"smpte2084"` or `"arib-std-b67"` on the video stream.
  - An audio file with cover art has a "video" stream whose `disposition["attached_pic"]` is `1`. That is not a video.
  - For a file that is not media, ffprobe exits with a non-zero code.
- The two test files below are given complete. They are the definition of done. Do not change them.

## Files
Use LF line endings and no byte-order mark in every file. Create and edit files with your file tool, not with shell commands. Use only ASCII characters.

### Replace `backend/Dockerfile`
The only change is the new `RUN apt-get` instruction before `WORKDIR`. The whole file must be exactly:

```dockerfile
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt ./
RUN pip install --root-user-action=ignore -r requirements.txt

COPY . .

RUN useradd --create-home --uid 10001 moments
USER moments

EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
```

### Create `backend/app/media.py`
Module-level names:

- `HDR_TRANSFERS = {"smpte2084", "arib-std-b67"}`
- `class MediaError(Exception)`: raised when a source cannot be used as a video. Its message is a short plain sentence fragment, as given below.
- A frozen dataclass:

  ```python
  @dataclass(frozen=True)
  class MediaInfo:
      duration_seconds: float
      width: int
      height: int
      rotation: int
      video_codec: str
      frame_rate: float | None
      has_audio: bool
      is_hdr: bool
      recorded_at: datetime | None
  ```

- `def probe(source: str) -> MediaInfo`

`probe` does this, in order:
1. Runs `["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", source]` with `subprocess.run(..., capture_output=True, text=True, timeout=120)`. Pass the arguments as a list; never use `shell=True`.
2. If the run times out: `raise MediaError("ffprobe took too long")`.
3. If the exit code is not 0, or the output is not valid JSON: `raise MediaError("ffprobe could not read the file")`.
4. Takes the video streams: streams with `codec_type == "video"` whose `disposition.attached_pic` is missing or 0. If there are none: `raise MediaError("the file has no video stream")`. Uses the first one.
5. Duration: `format["duration"]` as a float; if that is missing, the video stream's `duration`. If neither can be read as a number: `raise MediaError("the file has no duration")`.
6. Rotation: the `rotation` value from `side_data_list` if present, otherwise the `rotate` tag, otherwise 0; converted with `int(value) % 360` so that `-90` becomes `270`. A `rotate` tag that is not a number counts as 0.
7. `width` and `height`: the stream's values, swapped when the rotation is 90 or 270. They describe the picture as a person sees it.
8. `video_codec`: the stream's `codec_name`.
9. `frame_rate`: `avg_frame_rate` as a float (numerator divided by denominator). `None` when the value is missing, malformed, or has a zero numerator or denominator.
10. `has_audio`: true when any stream has `codec_type == "audio"`.
11. `is_hdr`: true when the video stream's `color_transfer` is in `HDR_TRANSFERS`.
12. `recorded_at`: look at `format["tags"]` with the tag names compared in lower case; try `creation_time` first, then `com.apple.quicktime.creationdate`; parse with `datetime.fromisoformat`; a value that does not parse is skipped; a result without a time zone is given UTC. `None` when nothing parses.

### Create `backend/tests/clips.py`
Helpers that generate small test clips with ffmpeg. Exactly:

```python
import subprocess
from pathlib import Path

FFMPEG = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y"]
CREATION_TIME = "2026-07-04T10:20:30Z"


def _video(size: str, rate: int, seconds: float) -> list[str]:
    return ["-f", "lavfi", "-i", f"testsrc2=size={size}:rate={rate}:duration={seconds}"]


def _tone(seconds: float) -> list[str]:
    return ["-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=48000:duration={seconds}"]


def _run(args: list[str]) -> None:
    subprocess.run(FFMPEG + args, check=True, capture_output=True)


def make_plain_clip(path: Path, seconds: float = 3) -> Path:
    """H.264 and AAC in MP4, 640x360, 30 frames per second, with a creation time."""
    _run(
        _video("640x360", 30, seconds)
        + _tone(seconds)
        + ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest"]
        + ["-metadata", f"creation_time={CREATION_TIME}", str(path)]
    )
    return path


def make_phone_clip(path: Path, seconds: float = 3) -> Path:
    """Like phone footage: HEVC in MOV, variable frame rate, rotated 90 degrees, with a creation time."""
    unrotated = path.with_name(path.stem + "_unrotated.mov")
    _run(
        _video("640x360", 30, seconds)
        + _tone(seconds)
        + ["-vf", "select='not(eq(mod(n\\,5)\\,3))'", "-fps_mode", "vfr"]
        + ["-c:v", "libx265", "-x265-params", "log-level=error", "-tag:v", "hvc1", "-pix_fmt", "yuv420p"]
        + ["-c:a", "aac", "-shortest", "-metadata", f"creation_time={CREATION_TIME}", str(unrotated)]
    )
    _run(["-display_rotation", "90", "-i", str(unrotated), "-c", "copy", "-map_metadata", "0", str(path)])
    unrotated.unlink()
    return path


def make_hdr_clip(path: Path, seconds: float = 3) -> Path:
    """HDR footage: 10-bit HEVC in MOV with HLG colour tags."""
    x265 = "log-level=error:colorprim=bt2020:transfer=arib-std-b67:colormatrix=bt2020nc"
    _run(
        _video("640x360", 30, seconds)
        + _tone(seconds)
        + ["-c:v", "libx265", "-x265-params", x265, "-tag:v", "hvc1", "-pix_fmt", "yuv420p10le"]
        + ["-color_primaries", "bt2020", "-color_trc", "arib-std-b67", "-colorspace", "bt2020nc"]
        + ["-c:a", "aac", "-shortest", str(path)]
    )
    return path


def make_silent_clip(path: Path, seconds: float = 2) -> Path:
    """H.264 in MP4 with no audio and no creation time, 320x240, 25 frames per second."""
    _run(_video("320x240", 25, seconds) + ["-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)])
    return path


def make_audio_only(path: Path, seconds: float = 2) -> Path:
    """A tone with no video stream."""
    _run(_tone(seconds) + ["-c:a", "aac", str(path)])
    return path
```

### Create `backend/tests/test_media_probe.py`
Exactly:

```python
from datetime import datetime, timezone
from pathlib import Path

import pytest

from app.media import MediaError, probe
from tests.clips import make_audio_only, make_hdr_clip, make_phone_clip, make_plain_clip, make_silent_clip

RECORDED = datetime(2026, 7, 4, 10, 20, 30, tzinfo=timezone.utc)


def test_probe_plain_clip(tmp_path: Path) -> None:
    info = probe(str(make_plain_clip(tmp_path / "plain.mp4")))
    assert info.duration_seconds == pytest.approx(3.0, abs=0.1)
    assert (info.width, info.height, info.rotation) == (640, 360, 0)
    assert info.video_codec == "h264"
    assert info.frame_rate == pytest.approx(30.0, abs=0.01)
    assert info.has_audio is True
    assert info.is_hdr is False
    assert info.recorded_at == RECORDED


def test_probe_phone_clip(tmp_path: Path) -> None:
    info = probe(str(make_phone_clip(tmp_path / "phone.mov")))
    assert info.video_codec == "hevc"
    assert info.rotation == 90
    assert (info.width, info.height) == (360, 640)
    assert info.frame_rate is not None and 23.0 < info.frame_rate < 26.0
    assert info.duration_seconds == pytest.approx(3.0, abs=0.1)
    assert info.has_audio is True
    assert info.recorded_at == RECORDED


def test_probe_hdr_clip(tmp_path: Path) -> None:
    info = probe(str(make_hdr_clip(tmp_path / "hdr.mov")))
    assert info.is_hdr is True
    assert info.video_codec == "hevc"
    assert (info.width, info.height) == (640, 360)


def test_probe_silent_clip(tmp_path: Path) -> None:
    info = probe(str(make_silent_clip(tmp_path / "silent.mp4")))
    assert info.has_audio is False
    assert info.recorded_at is None
    assert (info.width, info.height) == (320, 240)
    assert info.frame_rate == pytest.approx(25.0, abs=0.01)
    assert info.duration_seconds == pytest.approx(2.0, abs=0.1)


def test_probe_rejects_a_file_that_is_not_media(tmp_path: Path) -> None:
    path = tmp_path / "notvideo.mp4"
    path.write_text("this is not a video")
    with pytest.raises(MediaError):
        probe(str(path))


def test_probe_rejects_a_missing_file(tmp_path: Path) -> None:
    with pytest.raises(MediaError):
        probe(str(tmp_path / "missing.mp4"))


def test_probe_rejects_audio_without_video(tmp_path: Path) -> None:
    with pytest.raises(MediaError, match="no video stream"):
        probe(str(make_audio_only(tmp_path / "tone.m4a")))
```

## Examples
`probe()` on the clip made by `make_phone_clip` returns values like:

```
MediaInfo(duration_seconds=3.0, width=360, height=640, rotation=90, video_codec='hevc', frame_rate=24.27, has_audio=True, is_hdr=False, recorded_at=datetime(2026, 7, 4, 10, 20, 30, tzinfo=timezone.utc))
```

The stored picture is 640 by 360; because of the rotation the displayed size is 360 by 640.

## Constraints
- Python 3.13. Standard library only in `media.py` (`json`, `subprocess`, `dataclasses`, `datetime`). No new Python dependency; do not change `backend/requirements.in` or `backend/requirements.txt`.
- The only new system package is `ffmpeg`, installed in the Dockerfile exactly as shown.
- Type hints on every function you write. No comments that restate the code.
- Do not change the two test files after creating them. If you believe a test is wrong, say so in your report and stop.
- Do not create or change any file other than the four named above and your report. In particular do not change other files under `backend/app/` or `backend/tests/`, `compose.yaml`, `frontend/`, `README.md`, `AGENTS.md`, `.vscode/tasks.json` or anything under `agent/` except your report.

## Settings
- runMinutes: 9
- reason: the dispatch skill requires the coder to run in the foreground, and the supervisor's tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order. Other containers of this project may already be running; leave them as they are and do not run `docker compose down`.

- `docker compose build backend`: exit code 0. Installing ffmpeg can take a few minutes if it is not cached; wait for it and do not start it twice.
- `docker compose run --rm backend ffmpeg -version`: exit code 0, and the first line of output starts with `ffmpeg version 7`.
- `docker compose run --rm backend pytest -q`: exit code 0, and the last line of output starts with `25 passed`. (Before this task it reports 18 passed.)
