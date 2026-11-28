## Attempt 1

Status: DONE

### Files changed
- `backend/app/media.py`: added `from pathlib import Path` import; appended `FFMPEG`, `TONE_MAP`, `THUMBNAIL_LONG_SIDE`, `PREVIEW_LONG_SIDE`, `PREVIEW_MAX_FRAME_RATE` constants; added `TranscodeError`; added `scale_filter`, `video_filters`, `preview_frame_rate`, `ffmpeg_timeout`, `run_ffmpeg`, `make_thumbnail`, `make_preview`. Nothing that existed was changed.
- `backend/tests/clips.py`: added `make_large_clip` at the end of the file. Nothing else changed.
- `backend/tests/test_media_transform.py`: created exactly as the spec specifies.

### Commands run
- `docker compose build backend`: exit code 0.
- `docker compose run --rm backend pytest -q`: exit code 0; last line `83 passed in 73.43s (0:01:13)`.

### Review notes addressed
None (attempt 1).

### Notes
- No existing code was changed apart from the import line; the two new functions and the helper functions are additive.
- All three files use LF line endings, no byte-order mark, ASCII only.