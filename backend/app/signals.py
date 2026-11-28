"""Reads the signals the analysis of a video looks at: how loud and how noise-like its sound is, half a
second at a time, and where its picture cuts to a new scene.

The sound is decoded once by ffmpeg into a file of raw samples, which is then read a window at a
time, so neither the video nor its whole sound is ever held in memory.
"""
import math
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy

from app.media import run_ffmpeg

# The sound is decoded to mono 16-bit samples at 16 kHz: enough for loudness and noisiness, and the
# rate the speech recogniser expects, so one decoded file serves both.
SAMPLE_RATE = 16000
BYTES_PER_SAMPLE = 2
# The sound is measured in windows of half a second.
WINDOW_SECONDS = 0.5
WINDOW_SAMPLES = int(SAMPLE_RATE * WINDOW_SECONDS)
# A last window shorter than a quarter of a second is too short to measure and is dropped.
MIN_WINDOW_SAMPLES = WINDOW_SAMPLES // 2
# The level given to a window of pure silence, in dB below full scale; also the lowest level reported.
SILENCE_DB = -100.0
# The picture is scaled to this width before scene detection: cuts are as visible and it is faster.
SCENE_SCALE_WIDTH = 320
# ffmpeg's scdet reports a cut when its score, from 0 to 100, is at least this.
SCENE_THRESHOLD = 10


@dataclass(frozen=True)
class SoundWindow:
    """Half a second of sound.

    start_seconds is where the window starts in the video. level_db is its loudness in dB below full
    scale, from SILENCE_DB up to 0. flatness is its spectral flatness from 0 to 1: near 0 for tones,
    music and speech, higher for noise-like sound such as a crowd, applause or wind.
    """

    start_seconds: float
    level_db: float
    flatness: float


@dataclass(frozen=True)
class SceneChange:
    """A cut to a new scene: where it happens in the video, and ffmpeg's score for it from 0 to 100."""

    at_seconds: float
    score: float


def extract_sound(source: str, output: Path, timeout: float) -> None:
    """Decode the sound of the video at source to a file of raw 16-bit mono samples, one file for
    loudness, noisiness and the speech recogniser.

    source is a path or a URL that ffmpeg reads itself. Raises TranscodeError when ffmpeg fails,
    which includes a source that has no sound, or takes longer than timeout seconds.
    """
    run_ffmpeg(
        ["-i", source, "-vn", "-ac", "1", "-ar", str(SAMPLE_RATE), "-f", "s16le", "-acodec", "pcm_s16le", str(output)],
        timeout,
    )


def window_level_db(samples: numpy.ndarray) -> float:
    """Return the loudness of a window of samples in dB below full scale, from SILENCE_DB up to 0."""
    rms = float(numpy.sqrt(numpy.mean(samples * samples)))
    if rms <= 0:
        return SILENCE_DB
    return max(SILENCE_DB, 20 * math.log10(rms))


def window_flatness(samples: numpy.ndarray) -> float:
    """Return the spectral flatness of a window of samples, from 0 to 1.

    Near 0 for tones, music and speech; higher for noise-like sound such as a crowd, applause or
    wind. A window of pure silence returns 0.0, because pure silence must never look like noise.
    """
    power = numpy.abs(numpy.fft.rfft(samples * numpy.hanning(len(samples)))) ** 2
    if not numpy.any(power > 0):
        return 0.0
    # A tiny constant keeps the logarithm of empty frequency bins finite.
    power = power + 1e-12
    return float(numpy.exp(numpy.mean(numpy.log(power))) / numpy.mean(power))


def read_sound_windows(path: Path) -> list[SoundWindow]:
    """Read the raw samples file written by extract_sound, half a second at a time.

    A last window shorter than a quarter of a second is dropped, and the file is never read whole.
    """
    windows = []
    with open(path, "rb") as sound:
        index = 0
        while True:
            data = sound.read(WINDOW_SAMPLES * BYTES_PER_SAMPLE)
            if len(data) < MIN_WINDOW_SAMPLES * BYTES_PER_SAMPLE:
                break
            samples = numpy.frombuffer(data, dtype="<i2").astype(numpy.float32) / 32768.0
            windows.append(
                SoundWindow(
                    start_seconds=index * WINDOW_SECONDS,
                    level_db=window_level_db(samples),
                    flatness=window_flatness(samples),
                )
            )
            index += 1
    return windows


def parse_scene_changes(text: str) -> list[SceneChange]:
    """Parse the metadata report that read_scene_changes writes into scene changes sorted by time.

    Lines before the first "frame:" line are ignored, and a block without both a time and a
    score is skipped.
    """
    blocks: list[dict[str, float]] = []
    current: dict[str, float] | None = None
    for line in text.splitlines():
        if line.startswith("frame:"):
            current = {}
            blocks.append(current)
            continue
        if current is None or "=" not in line:
            continue
        key, value = line.split("=", 1)
        if key in ("lavfi.scd.score", "lavfi.scd.time"):
            current[key] = float(value)
    changes = [
        SceneChange(at_seconds=block["lavfi.scd.time"], score=block["lavfi.scd.score"])
        for block in blocks
        if "lavfi.scd.score" in block and "lavfi.scd.time" in block
    ]
    return sorted(changes, key=lambda change: change.at_seconds)


def read_scene_changes(source: str, timeout: float) -> list[SceneChange]:
    """Find where the picture of the video at source cuts to a new scene.

    source is a path or a URL that ffmpeg reads itself. Raises TranscodeError when ffmpeg fails or
    takes longer than timeout seconds.
    """
    with tempfile.TemporaryDirectory() as directory:
        report = Path(directory) / "scenes.txt"
        filters = (
            f"scale={SCENE_SCALE_WIDTH}:-2,"
            f"scdet=threshold={SCENE_THRESHOLD}:sc_pass=1,"
            f"metadata=mode=print:file={report}"
        )
        run_ffmpeg(["-i", source, "-an", "-vf", filters, "-f", "null", "-"], timeout)
        text = report.read_text(encoding="utf-8") if report.exists() else ""
    return parse_scene_changes(text)
