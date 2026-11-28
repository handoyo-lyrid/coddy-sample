import json
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone

HDR_TRANSFERS = {"smpte2084", "arib-std-b67"}


class MediaError(Exception):
    pass


@dataclass(frozen=True)
class MediaInfo:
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
    if value is None:
        return None
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def _frame_rate(value: object) -> float | None:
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
