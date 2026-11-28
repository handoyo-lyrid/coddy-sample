## Attempt 1

Status: DONE

### Files changed
- `backend/app/clips.py`: added `from urllib.parse import quote`, `Header` in the `from fastapi import ...` line, `from fastapi.responses import StreamingResponse` and `from app.delivery import stream_object`. Added `MAX_FILE_NAME_LENGTH = 100` and `FORBIDDEN_IN_FILE_NAMES = '\\/:*?"<>|'` under `MIN_CLIP_SECONDS`, each with a `#` comment line above it. Added `ascii_file_name`, `utf8_file_name` and the `get_clip_file` route at the end of the file.
- `backend/tests/test_clip_file.py`: new test file, exactly as the spec gives it.

### Commands run
- `docker compose build backend`: exit code 0. Output ends with `Image moments-backend Built`.
- `docker compose run --rm backend pytest -q tests/test_clip_file.py tests/test_clips_api.py tests/test_documentation.py`: exit code 0. Output: `71 passed in 10.91s`.

### Review notes addressed
Nothing to address; first attempt.

### Notes
None.
