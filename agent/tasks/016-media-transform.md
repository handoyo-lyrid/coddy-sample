# 016: Make a thumbnail and a preview of a video

## Goal
Two functions in `backend/app/media.py` turn any uploaded video into what the library shows: `make_thumbnail` writes one JPEG frame, and `make_preview` writes an MP4 that every browser can play (H.264, standard colour, upright, constant frame rate). They must cope with phone footage: HEVC, rotation metadata, variable frame rate and HDR.

## Context
- Nothing is installed on the host. Python and ffmpeg run only in containers. Do not run `pip`, `python`, `node` or `ffmpeg` on the host.
- `backend/app/media.py` already has `MediaError`, `MediaInfo` and `probe(source)`. You add to the end of the file and change nothing that exists, apart from import lines.
- Both functions take `source: str` (a file path or an `http://` URL, passed to ffmpeg unchanged), `info: MediaInfo` (what `probe` returned for that source) and `output: Path` (where to write). They return nothing.
- Every ffmpeg option below was tried with ffmpeg 7.1 on generated clips. Use the argument lists exactly as written; do not add, drop or reorder options.
  - ffmpeg applies rotation metadata by itself, so the output is upright without any extra filter.
  - HDR input must be converted to standard colour ("tone mapping") or it looks washed out. That is the `TONE_MAP` filter chain, used only when `info.is_hdr` is true.
  - `-map 0:a:0?` takes the first audio stream if there is one; the question mark makes it optional.
  - `-movflags +faststart` puts the index at the front of the file so a browser can start playing before it has the whole file.
  - `-map_metadata -1` keeps the source's metadata (which can include a location) out of the preview.
- An ffmpeg failure is not the same as "this is not a video": it may be temporary. So it raises a new exception, `TranscodeError`, not `MediaError`.
- The test file below is given complete. It is the definition of done. Do not change it. These tests encode video and take about a minute.

## Files
Use LF line endings and no byte-order mark in every file. Create and edit files with your file tool. If your file tool fails, you may write a file through the shell, but then check that it has LF line endings, no byte-order mark and only ASCII characters. Do not use git to restore or change files.

### Change `backend/app/media.py`
Add the import `from pathlib import Path`. Add the following at the end of the file.

Constants:

```python
FFMPEG = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y"]
TONE_MAP = (
    "zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,"
    "tonemap=tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv"
)
THUMBNAIL_LONG_SIDE = 640
PREVIEW_LONG_SIDE = 1280
PREVIEW_MAX_FRAME_RATE = 30.0
```

`class TranscodeError(Exception)`: raised when ffmpeg fails or takes too long.

Functions, with exactly these names and signatures:

- `scale_filter(long_side: int) -> str` returns this text, with `{long_side}` filled in twice. It limits the longer side, keeps the shape, never enlarges, and keeps both sides even:

  ```
  scale=w='min({long_side},iw)':h='min({long_side},ih)':force_original_aspect_ratio=decrease:force_divisible_by=2
  ```

- `video_filters(info: MediaInfo, long_side: int) -> str`: `TONE_MAP` followed by a comma and `scale_filter(long_side)` when `info.is_hdr` is true; otherwise just `scale_filter(long_side)`.

- `preview_frame_rate(info: MediaInfo) -> float`: `PREVIEW_MAX_FRAME_RATE` when `info.frame_rate` is `None`; otherwise the smaller of `info.frame_rate` and `PREVIEW_MAX_FRAME_RATE`.

- `ffmpeg_timeout(info: MediaInfo) -> float`: `max(600.0, info.duration_seconds * 20)` seconds.

- `run_ffmpeg(arguments: list[str], timeout: float) -> None`: runs `subprocess.run(FFMPEG + arguments, capture_output=True, text=True, timeout=timeout)`. Never `shell=True`.
  - On `subprocess.TimeoutExpired`: `raise TranscodeError("ffmpeg took too long")`.
  - On a non-zero exit code: `raise TranscodeError("ffmpeg failed: " + <last line>)`, where `<last line>` is the last line of `result.stderr` after `strip()`, cut to 300 characters, or the text `no error message` when stderr is empty.

- `make_thumbnail(source: str, info: MediaInfo, output: Path) -> None`: with `seek = min(1.0, info.duration_seconds / 2)`, calls `run_ffmpeg` with `ffmpeg_timeout(info)` and exactly these arguments:

  ```python
  ["-ss", f"{seek:.3f}", "-i", source, "-frames:v", "1", "-vf", video_filters(info, THUMBNAIL_LONG_SIDE), "-q:v", "3", str(output)]
  ```

- `make_preview(source: str, info: MediaInfo, output: Path) -> None`: calls `run_ffmpeg` with `ffmpeg_timeout(info)` and exactly these arguments, in this order:

  ```python
  ["-i", source, "-map", "0:v:0", "-map", "0:a:0?",
   "-vf", video_filters(info, PREVIEW_LONG_SIDE) + ",format=yuv420p",
   "-r", f"{preview_frame_rate(info):.3f}", "-fps_mode", "cfr",
   "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-profile:v", "high",
   "-c:a", "aac", "-b:a", "128k", "-ac", "2",
   "-movflags", "+faststart", "-map_metadata", "-1", str(output)]
  ```

### Change `backend/tests/clips.py`
Add one function at the end of the file. Change nothing else in it.

```python
def make_large_clip(path: Path, seconds: float = 1) -> Path:
    """H.264 in MP4, 1920x1080, 30 frames per second, no audio. Larger than a preview may be."""
    _run(_video("1920x1080", 30, seconds) + ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(path)])
    return path
```

### Create `backend/tests/test_media_transform.py`
Exactly:

```python
import json
import subprocess
from dataclasses import replace
from pathlib import Path

import pytest

from app.media import TranscodeError, make_preview, make_thumbnail, preview_frame_rate, probe
from tests.clips import make_hdr_clip, make_large_clip, make_phone_clip, make_plain_clip, make_silent_clip


def streams(path: Path) -> dict[str, dict]:
    command = ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)]
    data = json.loads(subprocess.run(command, capture_output=True, text=True, check=True).stdout)
    return {stream["codec_type"]: stream for stream in data["streams"]}


def preview_of(clip: Path) -> Path:
    output = clip.with_name(clip.stem + "_preview.mp4")
    make_preview(str(clip), probe(str(clip)), output)
    return output


def thumbnail_of(clip: Path) -> Path:
    output = clip.with_name(clip.stem + "_thumbnail.jpg")
    make_thumbnail(str(clip), probe(str(clip)), output)
    return output


def index_is_at_the_front(path: Path) -> bool:
    data = path.read_bytes()
    return 0 <= data.find(b"moov") < data.find(b"mdat")


def test_preview_of_a_plain_clip_plays_in_a_browser(tmp_path: Path) -> None:
    preview = preview_of(make_plain_clip(tmp_path / "plain.mp4"))
    info = probe(str(preview))
    assert (info.video_codec, info.width, info.height, info.rotation) == ("h264", 640, 360, 0)
    assert info.duration_seconds == pytest.approx(3.0, abs=0.2)
    assert info.frame_rate == pytest.approx(30.0, abs=0.01)
    found = streams(preview)
    assert found["video"]["pix_fmt"] == "yuv420p"
    assert found["video"]["profile"] == "High"
    assert (found["audio"]["codec_name"], found["audio"]["channels"]) == ("aac", 2)
    assert index_is_at_the_front(preview)


def test_preview_does_not_copy_source_metadata(tmp_path: Path) -> None:
    clip = make_plain_clip(tmp_path / "plain.mp4")
    assert probe(str(clip)).recorded_at is not None
    assert probe(str(preview_of(clip))).recorded_at is None


def test_preview_of_phone_footage_is_upright_and_constant_rate(tmp_path: Path) -> None:
    preview = preview_of(make_phone_clip(tmp_path / "phone.mov"))
    info = probe(str(preview))
    assert (info.video_codec, info.width, info.height, info.rotation) == ("h264", 360, 640, 0)
    assert info.has_audio is True
    assert info.duration_seconds == pytest.approx(3.0, abs=0.2)
    video = streams(preview)["video"]
    assert video["r_frame_rate"] == video["avg_frame_rate"]
    assert info.frame_rate is not None and 23.0 < info.frame_rate < 26.0


def test_preview_of_hdr_footage_is_standard_range(tmp_path: Path) -> None:
    clip = make_hdr_clip(tmp_path / "hdr.mov")
    assert probe(str(clip)).is_hdr is True
    preview = preview_of(clip)
    assert probe(str(preview)).is_hdr is False
    video = streams(preview)["video"]
    assert (video["codec_name"], video["pix_fmt"]) == ("h264", "yuv420p")
    assert video.get("color_transfer") == "bt709"


def test_preview_of_a_silent_clip_has_no_audio(tmp_path: Path) -> None:
    preview = preview_of(make_silent_clip(tmp_path / "silent.mp4"))
    info = probe(str(preview))
    assert info.has_audio is False
    assert info.frame_rate == pytest.approx(25.0, abs=0.01)


def test_preview_is_scaled_down_but_never_up(tmp_path: Path) -> None:
    large = probe(str(preview_of(make_large_clip(tmp_path / "large.mp4"))))
    assert (large.width, large.height) == (1280, 720)
    small = probe(str(preview_of(make_silent_clip(tmp_path / "small.mp4"))))
    assert (small.width, small.height) == (320, 240)


def test_thumbnail_is_a_jpeg_of_the_displayed_picture(tmp_path: Path) -> None:
    plain = streams(thumbnail_of(make_plain_clip(tmp_path / "plain.mp4")))["video"]
    assert (plain["codec_name"], plain["width"], plain["height"]) == ("mjpeg", 640, 360)
    phone = streams(thumbnail_of(make_phone_clip(tmp_path / "phone.mov")))["video"]
    assert (phone["codec_name"], phone["width"], phone["height"]) == ("mjpeg", 360, 640)
    large = streams(thumbnail_of(make_large_clip(tmp_path / "large.mp4")))["video"]
    assert (large["width"], large["height"]) == (640, 360)


def test_thumbnail_of_hdr_footage(tmp_path: Path) -> None:
    thumbnail = thumbnail_of(make_hdr_clip(tmp_path / "hdr.mov"))
    assert streams(thumbnail)["video"]["codec_name"] == "mjpeg"
    assert thumbnail.stat().st_size > 1000


def test_thumbnail_of_a_clip_shorter_than_a_second(tmp_path: Path) -> None:
    thumbnail = thumbnail_of(make_plain_clip(tmp_path / "short.mp4", seconds=0.4))
    assert streams(thumbnail)["video"]["codec_name"] == "mjpeg"


def test_frame_rate_of_the_preview(tmp_path: Path) -> None:
    info = probe(str(make_silent_clip(tmp_path / "silent.mp4")))
    assert preview_frame_rate(replace(info, frame_rate=None)) == 30.0
    assert preview_frame_rate(replace(info, frame_rate=59.94)) == 30.0
    assert preview_frame_rate(replace(info, frame_rate=24.27)) == 24.27


def test_a_source_ffmpeg_cannot_read_raises_transcode_error(tmp_path: Path) -> None:
    info = probe(str(make_silent_clip(tmp_path / "silent.mp4")))
    with pytest.raises(TranscodeError, match="ffmpeg failed"):
        make_preview(str(tmp_path / "missing.mp4"), info, tmp_path / "out.mp4")
    with pytest.raises(TranscodeError, match="ffmpeg failed"):
        make_thumbnail(str(tmp_path / "missing.mp4"), info, tmp_path / "out.jpg")
```

## Examples
What the functions produce, as `probe()` and ffprobe report it:

| Source clip | Preview | Thumbnail |
|---|---|---|
| plain, H.264 640x360, 30 fps, audio | H.264 High, yuv420p, 640x360, 30 fps, AAC stereo, index at the front, no creation time | JPEG 640x360 |
| phone, HEVC stored 640x360 with rotation 90, variable rate about 24.27 fps | 360x640, rotation 0, constant 24.27 fps | JPEG 360x640 |
| HDR, HEVC 10-bit HLG | yuv420p, colour transfer bt709 | JPEG |
| large, 1920x1080 | 1280x720 | JPEG 640x360 |
| silent, 320x240, 25 fps | 320x240 (not enlarged), 25 fps, no audio stream | |

## Constraints
- Python 3.13. Standard library only in `media.py`. No new dependency; do not change `backend/requirements.in` or `backend/requirements.txt`.
- Do not change `probe`, `MediaInfo`, `MediaError` or the private helpers already in `media.py`.
- Type hints on every function you write. No comments that restate the code.
- Do not change the test file after creating it, and do not change `backend/tests/test_media_probe.py`. If you believe a test is wrong, say so in your report and stop.
- Do not create or change any file other than the three named above and your report. In particular do not change other tests, `backend/Dockerfile`, `compose.yaml`, `frontend/`, `README.md`, `AGENTS.md`, `.vscode/tasks.json` or anything under `agent/` except your report.

## Settings
- runMinutes: 9
- reason: the dispatch skill requires the coder to run in the foreground, and the supervisor's tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order. Other containers of this project may already be running; leave them as they are and do not run `docker compose down`.

- `docker compose build backend`: exit code 0.
- `docker compose run --rm backend pytest -q`: exit code 0, and the last line of output starts with `83 passed`. (Before this task it reports 72 passed.) The run takes between one and two minutes; wait for it and do not start it twice.
