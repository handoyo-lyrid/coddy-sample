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
