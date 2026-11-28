from pathlib import Path

import numpy
import pytest

from app.media import TranscodeError
from app.signals import (
    SILENCE_DB,
    SceneChange,
    extract_sound,
    parse_scene_changes,
    read_scene_changes,
    read_sound_windows,
    window_flatness,
    window_level_db,
)
from tests.clips import (
    MOMENTS_CLIP_SECONDS,
    MOMENTS_CROWD,
    MOMENTS_CUTS,
    MOMENTS_LOUD,
    MOMENTS_SPEECH,
    make_moments_clip,
    make_plain_clip,
    make_silent_clip,
)

TIMEOUT = 120.0


def write_samples(path: Path, samples: numpy.ndarray) -> Path:
    """Write floats from -1 to 1 as the raw 16-bit samples that extract_sound produces."""
    path.write_bytes((samples * 32767).astype("<i2").tobytes())
    return path


@pytest.fixture(scope="module")
def moments_clip(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The generated 30 second clip with speech, a loud part, crowd noise and two cuts, made once."""
    return make_moments_clip(tmp_path_factory.mktemp("signals") / "moments.mp4")


@pytest.fixture(scope="module")
def moments_windows(moments_clip: Path, tmp_path_factory: pytest.TempPathFactory) -> dict[float, object]:
    """The sound windows of the moments clip, by start time."""
    sound = tmp_path_factory.mktemp("sound") / "sound.raw"
    extract_sound(str(moments_clip), sound, TIMEOUT)
    return {window.start_seconds: window for window in read_sound_windows(sound)}


def starts(first: float, last: float) -> list[float]:
    """The window start times from first up to but not including last, half a second apart."""
    return [first + 0.5 * step for step in range(int((last - first) / 0.5))]


def test_silence_has_the_lowest_level_and_no_flatness() -> None:
    silence = numpy.zeros(8000, dtype=numpy.float32)
    assert window_level_db(silence) == SILENCE_DB
    assert window_flatness(silence) == 0.0


def test_a_full_scale_square_wave_is_at_zero_db() -> None:
    square = numpy.where(numpy.arange(8000) % 40 < 20, 1.0, -1.0).astype(numpy.float32)
    assert window_level_db(square) == pytest.approx(0.0, abs=0.01)


def test_a_tone_is_flat_near_zero_and_noise_is_not() -> None:
    tone = (0.5 * numpy.sin(2 * numpy.pi * 440 * numpy.arange(8000) / 16000)).astype(numpy.float32)
    noise = numpy.random.default_rng(7).uniform(-0.5, 0.5, 8000).astype(numpy.float32)
    assert window_flatness(tone) < 0.01
    assert window_flatness(noise) > 0.3


def test_windows_are_half_a_second_and_a_short_last_one_is_dropped(tmp_path: Path) -> None:
    # 1.1 seconds: two full windows and a tenth of a second, which is too short to keep.
    short = read_sound_windows(write_samples(tmp_path / "short.raw", numpy.zeros(17600, dtype=numpy.float32)))
    assert [window.start_seconds for window in short] == [0.0, 0.5]
    # 1.3 seconds: the last 0.3 seconds are at least a quarter of a second, so they make a window.
    longer = read_sound_windows(write_samples(tmp_path / "longer.raw", numpy.zeros(20800, dtype=numpy.float32)))
    assert [window.start_seconds for window in longer] == [0.0, 0.5, 1.0]


def test_the_sound_of_a_clip_is_decoded_to_16_khz_mono(tmp_path: Path) -> None:
    sound = tmp_path / "sound.raw"
    extract_sound(str(make_plain_clip(tmp_path / "plain.mp4", seconds=2)), sound, TIMEOUT)
    assert abs(sound.stat().st_size - 2 * 16000 * 2) <= 2 * 1600


def test_a_clip_without_sound_cannot_be_decoded(tmp_path: Path) -> None:
    with pytest.raises(TranscodeError):
        extract_sound(str(make_silent_clip(tmp_path / "silent.mp4")), tmp_path / "sound.raw", TIMEOUT)


def test_the_moments_clip_has_a_window_every_half_second(moments_windows: dict[float, object]) -> None:
    assert sorted(moments_windows) == starts(0.0, MOMENTS_CLIP_SECONDS)


def test_the_loud_part_is_louder_than_the_quiet_parts(moments_windows: dict) -> None:
    for start in starts(*MOMENTS_LOUD):
        assert moments_windows[start].level_db > -30
    for start in starts(8.0, 11.0):
        assert moments_windows[start].level_db < -45


def test_crowd_noise_is_noise_like_and_the_loud_tone_and_speech_are_not(moments_windows: dict) -> None:
    for start in starts(*MOMENTS_CROWD):
        assert moments_windows[start].level_db > -30
        assert moments_windows[start].flatness > 0.05
    for start in starts(*MOMENTS_LOUD) + starts(MOMENTS_SPEECH[0], MOMENTS_SPEECH[0] + 2.0):
        assert moments_windows[start].flatness < 0.02


def test_the_cuts_between_shots_are_found(moments_clip: Path) -> None:
    changes = read_scene_changes(str(moments_clip), TIMEOUT)
    assert [round(change.at_seconds, 1) for change in changes] == list(MOMENTS_CUTS)
    assert all(change.score >= 10 for change in changes)


def test_a_single_shot_has_no_cuts(tmp_path: Path) -> None:
    assert read_scene_changes(str(make_plain_clip(tmp_path / "plain.mp4", seconds=3)), TIMEOUT) == []


def test_scene_changes_are_read_from_the_metadata_report() -> None:
    report = (
        "frame:1    pts:307200  pts_time:20\n"
        "lavfi.scd.mafd=27.450\n"
        "lavfi.scd.score=27.450\n"
        "lavfi.scd.time=20\n"
        "frame:0    pts:153600  pts_time:10\n"
        "lavfi.scd.mafd=29.268\n"
        "lavfi.scd.score=28.550\n"
        "lavfi.scd.time=10\n"
        "frame:2    pts:400000  pts_time:26\n"
        "lavfi.scd.mafd=12.000\n"
    )
    assert parse_scene_changes(report) == [
        SceneChange(at_seconds=10.0, score=28.55),
        SceneChange(at_seconds=20.0, score=27.45),
    ]


def test_an_empty_report_has_no_scene_changes() -> None:
    assert parse_scene_changes("") == []
