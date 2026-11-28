"""Makes the small video files the tests use, with ffmpeg, from a test pattern and a tone.

No media file is kept in the repository.
"""
import subprocess
from pathlib import Path

# The start of every ffmpeg command here: never read from the keyboard, print only errors,
# and overwrite the output file.
FFMPEG = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y"]
# The creation time written into the clips that have one; tests compare the recording time
# they read with it.
CREATION_TIME = "2026-07-04T10:20:30Z"


def _video(size: str, rate: int, seconds: float) -> list[str]:
    """Return the ffmpeg input arguments for a test pattern video of this picture size,
    frame rate and length in seconds."""
    return ["-f", "lavfi", "-i", f"testsrc2=size={size}:rate={rate}:duration={seconds}"]


def _tone(seconds: float) -> list[str]:
    """Return the ffmpeg input arguments for a 440 Hz tone of this length in seconds."""
    return ["-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=48000:duration={seconds}"]


def _run(args: list[str]) -> None:
    """Run ffmpeg with the common start and these arguments.

    Raises subprocess.CalledProcessError when ffmpeg fails.
    """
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


def make_large_clip(path: Path, seconds: float = 1) -> Path:
    """H.264 in MP4, 1920x1080, 30 frames per second, no audio. Larger than a preview may be."""
    _run(_video("1920x1080", 30, seconds) + ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(path)])
    return path
