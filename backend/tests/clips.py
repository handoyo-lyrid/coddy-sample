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


# Where the clip made by make_moments_clip has something to find, in seconds from its start. Tests
# compare what the analysis finds with these.
MOMENTS_CLIP_SECONDS = 30.0
MOMENTS_SPEECH = (3.0, 6.0)
MOMENTS_LOUD = (12.0, 16.0)
MOMENTS_CROWD = (20.0, 24.0)
MOMENTS_CUTS = (10.0, 20.0)
MOMENTS_WORDS = "Happy birthday to you. Look at the dolphins!"


def make_moments_clip(path: Path) -> Path:
    """H.264 and AAC in MP4, 640x360, 30 seconds, with something in it for the analysis to find.

    The picture is three shots of ten seconds each (a test pattern, colour bars, a fractal), so it cuts
    to a new scene at MOMENTS_CUTS. The sound is a quiet tone throughout, with a synthetic voice saying
    MOMENTS_WORDS from the start of MOMENTS_SPEECH, a loud tone during MOMENTS_LOUD and loud pink noise,
    which sounds like a cheering crowd, during MOMENTS_CROWD.
    """
    mix = (
        "[0:v][1:v][2:v]concat=n=3:v=1:a=0[v];"
        "[3:a]volume=-30dB[quiet];"
        f"[4:a]adelay={int(MOMENTS_SPEECH[0] * 1000)}:all=1[speech];"
        f"[5:a]adelay={int(MOMENTS_LOUD[0] * 1000)}:all=1[loud];"
        f"[6:a]adelay={int(MOMENTS_CROWD[0] * 1000)}:all=1[crowd];"
        "[quiet][speech][loud][crowd]amix=inputs=4:duration=first:normalize=0[a]"
    )
    loud_seconds = MOMENTS_LOUD[1] - MOMENTS_LOUD[0]
    crowd_seconds = MOMENTS_CROWD[1] - MOMENTS_CROWD[0]
    _run(
        ["-f", "lavfi", "-i", "testsrc2=size=640x360:rate=30:duration=10"]
        + ["-f", "lavfi", "-i", "smptebars=size=640x360:rate=30:duration=10"]
        + ["-f", "lavfi", "-i", "mandelbrot=size=640x360:rate=30,trim=duration=10"]
        + ["-f", "lavfi", "-i", f"sine=frequency=330:sample_rate=48000:duration={MOMENTS_CLIP_SECONDS}"]
        + ["-f", "lavfi", "-i", f"flite=text='{MOMENTS_WORDS}':voice=slt"]
        + ["-f", "lavfi", "-i", f"sine=frequency=880:sample_rate=48000:duration={loud_seconds}"]
        + ["-f", "lavfi", "-i", f"anoisesrc=color=pink:amplitude=0.5:seed=7:sample_rate=48000:duration={crowd_seconds}"]
        + ["-filter_complex", mix, "-map", "[v]", "-map", "[a]"]
        + ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ac", "2", str(path)]
    )
    return path
