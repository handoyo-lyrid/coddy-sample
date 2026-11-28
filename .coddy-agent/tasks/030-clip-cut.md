# 030: Cut a clip out of a video

## Goal
A function `make_clip` in `backend/app/media.py` that writes a chosen part of a video to a new MP4 file made for sharing: it plays on phones and in messaging apps, and it starts and ends where it was asked to, to a fraction of a second. A later task calls it from a background job. This task adds the function, a small helper for the frame rate, three constants, and their tests.

## Context
- `backend/app/media.py` already makes previews with ffmpeg (`make_preview`). The new function works the same way and uses the same helpers from that file: `run_ffmpeg`, `video_filters`, `ffmpeg_timeout`. Read the file first.
- Why the picture and the sound are encoded anew instead of copied: copying can only cut at key frames, and in phone footage those can be seconds apart. Encoding gives a cut on the exact frame.
- Why `-ss` stands in front of `-i`: there it makes ffmpeg seek in the input. Behind `-i` it would decode and throw away everything before the start, which takes minutes in a long video.
- Why all metadata is removed: a phone's file can carry the place where it was recorded, and a clip is made to be passed on.
- The source is a path or a URL that ffmpeg reads by itself. Nothing is loaded into Python's memory.

## Files

### Change `backend/app/media.py`
Add the following at the end of the file, after `make_preview`. Do not change anything that is already in the file.

Three constants, each with a `#` comment on the line above that says what it is and why:

```python
CLIP_LONG_SIDE = 1920
CLIP_MAX_FRAME_RATE = 60.0
CLIP_DEFAULT_FRAME_RATE = 30.0
```

- `CLIP_LONG_SIDE`: the longer side of an exported clip in pixels. Full HD is what phones and messaging apps expect. A smaller original is not enlarged.
- `CLIP_MAX_FRAME_RATE`: an exported clip has a constant frame rate of at most this many frames per second.
- `CLIP_DEFAULT_FRAME_RATE`: the frame rate of an exported clip when the original's is not known.

A helper:

```python
def clip_frame_rate(info: MediaInfo) -> float:
```

It returns `CLIP_DEFAULT_FRAME_RATE` when `info.frame_rate` is `None`, and otherwise the smaller of `info.frame_rate` and `CLIP_MAX_FRAME_RATE`.

The function:

```python
def make_clip(source: str, info: MediaInfo, start_seconds: float, length_seconds: float, output: Path) -> None:
```

It makes one call: `run_ffmpeg(arguments, ffmpeg_timeout(info))`, where `arguments` is exactly this list, in this order:

```python
[
    "-ss", f"{start_seconds:.3f}", "-i", source, "-t", f"{length_seconds:.3f}",
    "-map", "0:v:0", "-map", "0:a:0?",
    "-vf", video_filters(info, CLIP_LONG_SIDE) + ",format=yuv420p",
    "-r", f"{clip_frame_rate(info):.3f}", "-fps_mode", "cfr",
    "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-profile:v", "high",
    "-c:a", "aac", "-b:a", "160k", "-ac", "2",
    "-movflags", "+faststart", "-map_metadata", "-1", "-map_chapters", "-1", str(output),
]
```

What the arguments mean, for your docstring and comments (do not change them):

| Arguments | Meaning |
|---|---|
| `-ss START -i SOURCE -t LENGTH` | seek to the start in the input, then write LENGTH seconds |
| `-map 0:v:0 -map 0:a:0?` | the first video stream, and the first audio stream if there is one |
| `-vf ...` | the same filters as the preview (tone mapping for HDR, scaling), limited to `CLIP_LONG_SIDE`, then 8-bit 4:2:0 |
| `-r RATE -fps_mode cfr` | a constant frame rate |
| `-c:v libx264 -preset medium -crf 20 -profile:v high` | H.264 in good quality |
| `-c:a aac -b:a 160k -ac 2` | AAC stereo |
| `-movflags +faststart` | the index at the front of the file, so a player can start at once |
| `-map_metadata -1 -map_chapters -1` | no metadata and no chapters of the original |

The docstring of `make_clip` says: what it writes; that the picture and sound are encoded anew and why; that the file has no metadata of the original and why; that a cut that reaches past the end of the video stops at the end; and `Raises TranscodeError when ffmpeg fails or takes too long`. Put a `#` comment at the `-ss` argument that says why it stands in front of `-i`.

### Create `backend/tests/test_media_clip.py`
Exactly this content:

```python
import json
import subprocess
from dataclasses import replace
from pathlib import Path

import pytest

from app.media import TranscodeError, clip_frame_rate, make_clip, probe
from tests.clips import make_hdr_clip, make_large_clip, make_phone_clip, make_plain_clip, make_silent_clip


def streams(path: Path) -> dict[str, dict]:
    """Return ffprobe's description of the file's streams, by kind: "video", "audio"."""
    command = ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)]
    data = json.loads(subprocess.run(command, capture_output=True, text=True, check=True).stdout)
    return {stream["codec_type"]: stream for stream in data["streams"]}


def cut(source: Path, start_seconds: float, length_seconds: float) -> Path:
    """Cut a piece out of the source with make_clip and return the new file."""
    output = source.with_name(source.stem + "_clip.mp4")
    make_clip(str(source), probe(str(source)), start_seconds, length_seconds, output)
    return output


def index_is_at_the_front(path: Path) -> bool:
    """Whether the MP4's index comes before its data, so that a player can start at once."""
    data = path.read_bytes()
    return 0 <= data.find(b"moov") < data.find(b"mdat")


def test_seconds_10_to_20_of_a_clip_are_ten_seconds_with_video_and_audio(tmp_path: Path) -> None:
    clip = cut(make_plain_clip(tmp_path / "long.mp4", seconds=22), 10.0, 10.0)
    info = probe(str(clip))
    assert abs(info.duration_seconds - 10.0) < 0.5
    assert info.has_audio is True
    found = streams(clip)
    assert abs(float(found["video"]["duration"]) - 10.0) < 0.5
    assert abs(float(found["audio"]["duration"]) - 10.0) < 0.5


def test_a_clip_plays_on_phones_and_in_messaging_apps(tmp_path: Path) -> None:
    clip = cut(make_plain_clip(tmp_path / "plain.mp4", seconds=4), 1.0, 2.0)
    info = probe(str(clip))
    assert (info.video_codec, info.width, info.height, info.rotation) == ("h264", 640, 360, 0)
    assert info.frame_rate == pytest.approx(30.0, abs=0.01)
    found = streams(clip)
    assert found["video"]["pix_fmt"] == "yuv420p"
    assert found["video"]["profile"] == "High"
    assert found["video"]["r_frame_rate"] == found["video"]["avg_frame_rate"]
    assert (found["audio"]["codec_name"], found["audio"]["channels"]) == ("aac", 2)
    assert index_is_at_the_front(clip)


def test_a_clip_carries_no_metadata_of_the_original(tmp_path: Path) -> None:
    source = make_plain_clip(tmp_path / "plain.mp4", seconds=4)
    assert probe(str(source)).recorded_at is not None
    assert probe(str(cut(source, 1.0, 2.0))).recorded_at is None


def test_a_cut_starts_where_it_was_asked_to(tmp_path: Path) -> None:
    # Three seconds from second 20 of a 22 second video can only give the last two seconds.
    # A cut that wrongly started at the beginning would be three seconds long.
    clip = cut(make_plain_clip(tmp_path / "long.mp4", seconds=22), 20.0, 3.0)
    assert probe(str(clip)).duration_seconds == pytest.approx(2.0, abs=0.3)


def test_a_clip_of_phone_footage_is_upright_and_constant_rate(tmp_path: Path) -> None:
    clip = cut(make_phone_clip(tmp_path / "phone.mov", seconds=5), 1.0, 3.0)
    info = probe(str(clip))
    assert (info.video_codec, info.width, info.height, info.rotation) == ("h264", 360, 640, 0)
    assert info.has_audio is True
    assert info.duration_seconds == pytest.approx(3.0, abs=0.3)
    video = streams(clip)["video"]
    assert video["r_frame_rate"] == video["avg_frame_rate"]


def test_a_clip_of_hdr_footage_is_standard_range(tmp_path: Path) -> None:
    source = make_hdr_clip(tmp_path / "hdr.mov")
    assert probe(str(source)).is_hdr is True
    clip = cut(source, 0.5, 2.0)
    assert probe(str(clip)).is_hdr is False
    video = streams(clip)["video"]
    assert (video["codec_name"], video["pix_fmt"]) == ("h264", "yuv420p")
    assert video.get("color_transfer") == "bt709"


def test_a_clip_of_a_silent_video_has_no_audio(tmp_path: Path) -> None:
    clip = cut(make_silent_clip(tmp_path / "silent.mp4"), 0.5, 1.0)
    info = probe(str(clip))
    assert info.has_audio is False
    assert info.video_codec == "h264"


def test_a_full_hd_clip_keeps_its_size(tmp_path: Path) -> None:
    info = probe(str(cut(make_large_clip(tmp_path / "large.mp4"), 0.0, 1.0)))
    assert (info.width, info.height) == (1920, 1080)


def test_frame_rate_of_a_clip(tmp_path: Path) -> None:
    info = probe(str(make_silent_clip(tmp_path / "silent.mp4")))
    assert clip_frame_rate(replace(info, frame_rate=None)) == 30.0
    assert clip_frame_rate(replace(info, frame_rate=24.27)) == 24.27
    assert clip_frame_rate(replace(info, frame_rate=59.94)) == 59.94
    assert clip_frame_rate(replace(info, frame_rate=120.0)) == 60.0


def test_a_source_that_cannot_be_read_raises_transcode_error(tmp_path: Path) -> None:
    info = probe(str(make_silent_clip(tmp_path / "silent.mp4")))
    with pytest.raises(TranscodeError, match="ffmpeg failed"):
        make_clip(str(tmp_path / "missing.mp4"), info, 0.0, 1.0, tmp_path / "out.mp4")
```

## Constraints
- Python 3.13, ffmpeg 7.1 (already in the backend image). No new dependencies.
- New lines are at most 110 characters long.
- Do not create or change any file other than the two named above and your report. In particular do not change `backend/tests/clips.py` or `backend/tests/test_media_transform.py`.

## Settings
- runMinutes: 9
- reason: this machine has no dispatcher, so the supervisor starts the coder in the foreground, and its tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order. Do not run the whole test suite; the supervisor does that.

- `docker compose build backend`: exit code 0.
- `docker compose run --rm backend pytest -q tests/test_media_clip.py tests/test_documentation.py`: exit code 0, and the last line of the output contains `26 passed`. (Before this task `tests/test_media_clip.py` does not exist.) It takes about a minute.
