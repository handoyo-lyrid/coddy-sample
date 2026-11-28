"""Reads the facts about a video with ffprobe and makes its thumbnail and its preview with ffmpeg.

The source is always a path or a URL that ffmpeg reads by itself, so a video is never loaded into
this program's memory.
"""
import json
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

# Transfer characteristics that mean HDR: smpte2084 is PQ, used by HDR10 and Dolby Vision;
# arib-std-b67 is HLG, which phones record.
HDR_TRANSFERS = {"smpte2084", "arib-std-b67"}


class MediaError(Exception):
    """Raised when a file is not a usable video: ffprobe cannot read it, or it has no video stream,
    or no duration.

    Trying again cannot help, so the worker does not retry a job that fails with it.
    """
    pass


@dataclass(frozen=True)
class MediaInfo:
    """What probing found out about a video.

    width and height are the picture as it is shown, with the rotation already applied. rotation is the
    rotation the file asks for, in degrees from 0 to 359. video_codec is ffprobe's name for the codec,
    such as h264 or hevc. frame_rate is the average number of frames per second, or None when it is
    not known. recorded_at is the creation time from the file's metadata, or None when it has none.
    """
    duration_seconds: float
    width: int
    height: int
    rotation: int
    video_codec: str
    frame_rate: float | None
    has_audio: bool
    is_hdr: bool
    recorded_at: datetime | None


def _number(value: object) -> float | None:
    """Convert a value from ffprobe, which writes numbers as text such as "3.000000", to a float.

    Return None when it is missing or not a number.
    """
    if value is None:
        return None
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def _frame_rate(value: object) -> float | None:
    """Convert a frame rate that ffprobe writes as a fraction, such as "30000/1001", to frames per
    second.

    Return None when it is missing, not a fraction, or zero.
    """
    if not isinstance(value, str):
        return None
    try:
        numerator_raw, denominator_raw = value.split("/", 1)
        numerator = float(numerator_raw)
        denominator = float(denominator_raw)
    except (ValueError, AttributeError):
        return None
    if numerator == 0 or denominator == 0:
        return None
    return numerator / denominator


def _rotation(video: dict, tags: dict) -> int:
    """Return the rotation of the video stream in degrees, from 0 to 359.

    Newer files carry it in the stream's side data and older ones in a rotate tag; the side data wins.
    Return 0 when neither says anything usable.
    """
    side_data_list = video.get("side_data_list")
    if isinstance(side_data_list, list):
        for item in side_data_list:
            if isinstance(item, dict) and "rotation" in item:
                try:
                    return int(float(item["rotation"])) % 360
                except (TypeError, ValueError):
                    return 0
    rotate_tag = tags.get("rotate")
    if rotate_tag is not None:
        try:
            return int(float(rotate_tag)) % 360
        except (TypeError, ValueError):
            return 0
    return 0


def _recorded_at(format_data: dict) -> datetime | None:
    """Return the recording time from the container's tags: creation_time, or Apple's
    com.apple.quicktime.creationdate.

    A time without a zone is taken as UTC. Return None when no tag has a time that can be read.
    """
    raw_tags = format_data.get("tags")
    if not isinstance(raw_tags, dict):
        return None
    tags = {str(key).lower(): value for key, value in raw_tags.items()}
    for tag_name in ("creation_time", "com.apple.quicktime.creationdate"):
        raw = tags.get(tag_name)
        if raw is None:
            continue
        try:
            parsed = datetime.fromisoformat(str(raw))
        except (TypeError, ValueError):
            continue
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed
    return None


def probe(source: str) -> MediaInfo:
    """Read the facts about the video at source, a path or a URL, with ffprobe.

    It uses the first video stream that is not a cover picture.
    Raises MediaError when ffprobe fails or runs longer than 120 seconds, and when the file has no video
    stream or no duration.
    """
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", source],
            capture_output=True,
            text=True,
            timeout=120,
        )
    except subprocess.TimeoutExpired:
        raise MediaError("ffprobe took too long")
    if result.returncode != 0:
        raise MediaError("ffprobe could not read the file")
    try:
        data = json.loads(result.stdout)
    except ValueError:
        raise MediaError("ffprobe could not read the file")
    if not isinstance(data, dict):
        raise MediaError("ffprobe could not read the file")

    format_data = data.get("format")
    if not isinstance(format_data, dict):
        format_data = {}
    streams = data.get("streams")
    if not isinstance(streams, list):
        streams = []

    video: dict | None = None
    for stream in streams:
        if not isinstance(stream, dict):
            continue
        if stream.get("codec_type") != "video":
            continue
        disposition = stream.get("disposition")
        attached_pic = disposition.get("attached_pic", 0) if isinstance(disposition, dict) else 0
        if attached_pic:
            continue
        video = stream
        break
    if video is None:
        raise MediaError("the file has no video stream")

    duration = _number(format_data.get("duration"))
    if duration is None:
        duration = _number(video.get("duration"))
    if duration is None:
        raise MediaError("the file has no duration")

    stream_tags = video.get("tags")
    if not isinstance(stream_tags, dict):
        stream_tags = {}
    rotation = _rotation(video, stream_tags)

    width = int(video["width"])
    height = int(video["height"])
    if rotation in (90, 270):
        width, height = height, width

    has_audio = any(
        isinstance(stream, dict) and stream.get("codec_type") == "audio" for stream in streams
    )

    return MediaInfo(
        duration_seconds=duration,
        width=width,
        height=height,
        rotation=rotation,
        video_codec=str(video["codec_name"]),
        frame_rate=_frame_rate(video.get("avg_frame_rate")),
        has_audio=has_audio,
        is_hdr=video.get("color_transfer") in HDR_TRANSFERS,
        recorded_at=_recorded_at(format_data),
    )

# The start of every ffmpeg command: never read from the keyboard, print only errors,
# overwrite the output file.
FFMPEG = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y"]
# The filters that turn HDR into standard colour (BT.709). Without them an HDR video
# looks grey and washed out in a browser.
TONE_MAP = (
    "zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,"
    "tonemap=tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv"
)
# The longer side of the thumbnail and of the preview, in pixels. A smaller original is not enlarged.
THUMBNAIL_LONG_SIDE = 640
PREVIEW_LONG_SIDE = 1280
# The preview has a constant frame rate of at most this many frames per second.
PREVIEW_MAX_FRAME_RATE = 30.0


class TranscodeError(Exception):
    """Raised when ffmpeg fails or takes too long."""

    pass


def scale_filter(long_side: int) -> str:
    """Scale filter text: limits the longer side, keeps the shape, never enlarges, keeps both sides even."""
    return (
        f"scale=w='min({long_side},iw)':h='min({long_side},ih)':force_original_aspect_ratio=decrease:force_divisible_by=2"
    )


def video_filters(info: MediaInfo, long_side: int) -> str:
    """ffmpeg video filter chain for the source and the target long side."""
    if info.is_hdr:
        return TONE_MAP + "," + scale_filter(long_side)
    return scale_filter(long_side)


def preview_frame_rate(info: MediaInfo) -> float:
    """Frame rate for the preview, capped at PREVIEW_MAX_FRAME_RATE."""
    if info.frame_rate is None:
        return PREVIEW_MAX_FRAME_RATE
    return min(info.frame_rate, PREVIEW_MAX_FRAME_RATE)


def ffmpeg_timeout(info: MediaInfo) -> float:
    """Seconds ffmpeg may run before it is considered too long."""
    return max(600.0, info.duration_seconds * 20)


def run_ffmpeg(arguments: list[str], timeout: float) -> None:
    """Run ffmpeg with FFMPEG + arguments. Raises TranscodeError on timeout or non-zero exit."""
    try:
        result = subprocess.run(
            FFMPEG + arguments, capture_output=True, text=True, timeout=timeout
        )
    except subprocess.TimeoutExpired:
        raise TranscodeError("ffmpeg took too long")
    if result.returncode != 0:
        stderr = result.stderr.strip()
        last_line = stderr.splitlines()[-1] if stderr else "no error message"
        raise TranscodeError("ffmpeg failed: " + last_line[:300])


def make_thumbnail(source: str, info: MediaInfo, output: Path) -> None:
    """Write one JPEG frame near the start of the video to output."""
    seek = min(1.0, info.duration_seconds / 2)
    run_ffmpeg(
        ["-ss", f"{seek:.3f}", "-i", source, "-frames:v", "1", "-vf", video_filters(info, THUMBNAIL_LONG_SIDE), "-q:v", "3", str(output)],
        ffmpeg_timeout(info),
    )


def make_preview(source: str, info: MediaInfo, output: Path) -> None:
    """Write a browser-playable MP4 preview to output."""
    run_ffmpeg(
        ["-i", source, "-map", "0:v:0", "-map", "0:a:0?",
         "-vf", video_filters(info, PREVIEW_LONG_SIDE) + ",format=yuv420p",
         "-r", f"{preview_frame_rate(info):.3f}", "-fps_mode", "cfr",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-profile:v", "high",
         "-c:a", "aac", "-b:a", "128k", "-ac", "2",
         "-movflags", "+faststart", "-map_metadata", "-1", str(output)],
        ffmpeg_timeout(info),
    )

# The longer side of an exported clip in pixels. Full HD is what phones and messaging apps expect.
# A smaller original is not enlarged.
CLIP_LONG_SIDE = 1920
# An exported clip has a constant frame rate of at most this many frames per second.
CLIP_MAX_FRAME_RATE = 60.0
# The frame rate of an exported clip when the original's is not known.
CLIP_DEFAULT_FRAME_RATE = 30.0


def clip_frame_rate(info: MediaInfo) -> float:
    """Frame rate for a clip, capped at CLIP_MAX_FRAME_RATE.

    Return CLIP_DEFAULT_FRAME_RATE when the original's frame rate is not known.
    """
    if info.frame_rate is None:
        return CLIP_DEFAULT_FRAME_RATE
    return min(info.frame_rate, CLIP_MAX_FRAME_RATE)


def make_clip(
    source: str, info: MediaInfo, start_seconds: float, length_seconds: float, output: Path
) -> None:
    """Write a cut of the video at source to output, an MP4 that plays on phones and in messaging apps.

    The picture and the sound are encoded anew instead of copied, because copying can only cut at
    key frames, and in phone footage those can be seconds apart. The file carries no metadata of the
    original, because a phone's file can carry the place where it was recorded and a clip is made to
    be passed on. A cut that reaches past the end of the video stops at the end.

    Raises TranscodeError when ffmpeg fails or takes too long.
    """
    arguments = [
        # -ss stands in front of -i, so ffmpeg seeks in the input: behind -i it would decode and
        # throw away everything before the start, which takes minutes in a long video.
        "-ss", f"{start_seconds:.3f}", "-i", source, "-t", f"{length_seconds:.3f}",
        "-map", "0:v:0", "-map", "0:a:0?",
        "-vf", video_filters(info, CLIP_LONG_SIDE) + ",format=yuv420p",
        "-r", f"{clip_frame_rate(info):.3f}", "-fps_mode", "cfr",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-profile:v", "high",
        "-c:a", "aac", "-b:a", "160k", "-ac", "2",
        "-movflags", "+faststart", "-map_metadata", "-1", "-map_chapters", "-1", str(output),
    ]
    run_ffmpeg(arguments, ffmpeg_timeout(info))
