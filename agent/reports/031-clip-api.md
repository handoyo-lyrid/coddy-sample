## Attempt 1

Status: DONE

### Files changed
- `backend/app/schemas.py`: the import line became `from app.models import Clip, Video`, and the spec's block (`ClipCreate`, `ClipOut`, `ClipList` and `clip_to_out`) was added at the end with two empty lines before it, exactly as the spec gives it.
- `backend/app/clips.py`: new module with the clips routes under `/api/clips`: a module docstring, `MIN_CLIP_SECONDS = 0.5` with a `#` comment above it, `router = APIRouter(prefix="/api/clips")`, `get_clip_or_404`, `create_clip` (POST "", 201), `list_clips` (GET "") and `get_clip` (GET "/{clip_id}"). Each has a docstring; the shortest-clip 422 detail is built from `MIN_CLIP_SECONDS` with an f-string.
- `backend/app/main.py`: added `from app.clips import router as clips_router` after `from app import health` and `app.include_router(clips_router)` after `app.include_router(delivery_router)`. Nothing else changed.
- `backend/tests/test_clips_api.py`: new test file, exactly as the spec gives it.

### Commands run
- `docker compose build backend`: exit code 0. Output: `Image moments-backend Built`.
- `docker compose run --rm backend pytest -q tests/test_clips_api.py tests/test_documentation.py`: exit code 0. Output: `...............................................                          [100%]` then `47 passed in 5.99s`.

### Review notes addressed
Nothing to address; first attempt.

### Notes
- The file-writing tool did not work for this task; the four files were written with the shell patterns from the guide, and each was checked afterwards (no byte-order mark, LF line endings, ends with a newline).
- One line in `backend/app/clips.py` was 111 characters at first; it is split over three lines to keep lines at most 110 characters.
- `list_clips` does not look up `video_id`: an unknown video id gives an empty page and a total of 0 by the query itself, as the spec asks.
