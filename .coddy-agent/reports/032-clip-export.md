## Attempt 1

Status: DONE

### Files changed
- `backend/app/processing.py`: the module docstring now reads `"""Job handlers: turn an uploaded video into a library entry, and export a clip a person asked for."""`; the media import line now reads `from app.media import make_clip, make_preview, make_thumbnail, probe` and the models import line reads `from app.models import Clip, Video`; `MAX_CLIP_ERROR_LENGTH = 500` was added under `MAX_VIDEO_ERROR_LENGTH = 500`; `export_clip` and `export_clip_failed` were added after `process_video_failed` and before `HANDLERS`, and both are registered in `HANDLERS` and `FAILURE_HANDLERS` after their `process_video` entries.
- `backend/tests/test_clip_export.py`: new test file, exactly as the spec gives it.

### Commands run
- `docker compose build backend`: exit code 0. Output ends with `Image moments-backend Built`.
- `docker compose run --rm backend pytest -q tests/test_clip_export.py tests/test_processing.py tests/test_documentation.py`: exit code 0. Output: `31 passed in 55.50s`.

### Review notes addressed
Nothing to address; first attempt.

### Notes
None.
