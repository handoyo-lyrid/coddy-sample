## Attempt 1

Status: DONE

### Files changed
- `backend/app/media.py`: added three constants with a `#` comment above each (`CLIP_LONG_SIDE = 1920`, `CLIP_MAX_FRAME_RATE = 60.0`, `CLIP_DEFAULT_FRAME_RATE = 30.0`), the helper `clip_frame_rate`, and the function `make_clip` at the end of the file, after `make_preview`. No existing code was changed. The `make_clip` docstring says what it writes and why the picture and sound are encoded anew, why the file has no metadata of the original, that a cut that reaches past the end of the video stops at the end, and that it raises `TranscodeError` when ffmpeg fails or takes too long. A `#` comment at the `-ss` argument says why it stands in front of `-i`. `make_clip`'s signature is wrapped over three lines to keep lines at most 110 characters.
- `backend/tests/test_media_clip.py`: new test file, exactly as the spec gives it.

### Commands run
- `docker compose build backend`: exit code 0. Output: `Image moments-backend Built`.
- `docker compose run --rm backend pytest -q tests/test_media_clip.py tests/test_documentation.py`: exit code 0. Output: `..........................                                               [100%]` then `26 passed in 43.08s`.

### Review notes addressed
Nothing to address; first attempt.

### Notes
- The two pre-existing long lines in `backend/app/media.py` (lines 229 and 270, 122 and 138 characters) were left as they were; they are not lines this task added.
