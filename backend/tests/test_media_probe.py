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
