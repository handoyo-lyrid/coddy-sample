## Attempt 1

Status: DONE

### Files changed
- `backend/Dockerfile`: added the `RUN apt-get ... ffmpeg ...` instruction before `WORKDIR`; rest of the file unchanged.
- `backend/app/media.py` (new): `HDR_TRANSFERS`, `MediaError`, frozen `MediaInfo` dataclass and `probe()` running ffprobe with an argv list (never `shell=True`), 120 s timeout, parsing JSON, filtering cover-art video streams, and deriving rotation (side_data_list first, then the rotate tag, then 0; `int(value) % 360`), width/height swapped for 90/270 rotations, `avg_frame_rate` as a float or `None`, `is_hdr`, and `recorded_at` from the lower-cased `creation_time` or `com.apple.quicktime.creationdate` format tag (naive results read as UTC).
- `backend/tests/clips.py` (new): exact content from the spec; generates plain, phone (HEVC/MOV/VFR/rotated), HDR, silent and audio-only clips with ffmpeg.
- `backend/tests/test_media_probe.py` (new): exact content from the spec; 7 tests.

### Commands run
- `docker compose build backend`: exit code 0. Output ends with `Image moments-backend Built`. (`ffmpeg` apt layer was cached from a prior build; no reinstall needed.)
- `docker compose run --rm backend ffmpeg -version`: exit code 0. First line of output: `ffmpeg version 7.1.5-0+deb13u1 Copyright (c) 2000-2026 the FFmpeg developers`.
- `docker compose run --rm backend pytest -q`: exit code 0. Last line: `25 passed in 12.99s` (18 existing tests + the 7 new media-probe tests).

### Notes
- `docker compose down` was not run; other containers were left as they were.
- No test files were changed after creation; no acceptance command was weakened.
- `probe()` passes non-numeric `rotation`/`rotate` values as 0 and treats a missing/non-string `avg_frame_rate` as `None`, per the spec's fallback rules.
- The spec does not define behaviour for a video stream missing `width`/`height`/`codec_name`; such output would surface as a `KeyError` rather than a `MediaError` (ffprobe always emits these for a video stream).
