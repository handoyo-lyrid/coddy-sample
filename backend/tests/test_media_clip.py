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
