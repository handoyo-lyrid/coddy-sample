## Attempt 1

Status: DONE

### Files changed
- backend/app/config.py: added `upload_part_size_bytes: int = 16 * 1024 * 1024` after `s3_region`.
- backend/app/schemas.py: created, exactly as specified (`VideoCreate`, `VideoOut`, `UploadStarted`, `video_to_out`).
- backend/app/videos.py: created. Holds `MAX_PARTS = 10000`, `router = APIRouter(prefix="/api/videos")`, the `part_count`, `expected_part_length`, `display_name`, `original_key` and `get_video_or_404` helpers, and the one `POST /api/videos` route (plain `def`, 201) that opens the multipart upload and creates the row.
- backend/app/main.py: added `from app.videos import router as videos_router` and `app.include_router(videos_router)` directly after the `app = FastAPI(...)` line.
- backend/tests/conftest.py: replaced with the specified content, adding the `clean_library` fixture.
- backend/tests/test_upload_api.py: created, exactly as specified.

### Commands run
- `docker compose build backend`: exit code 0. `Image moments-backend Built`.
- `docker compose run --rm backend pytest -q`: exit code 0. Last line: `54 passed in 15.90s`
- `docker compose exec -T db psql -U moments -d moments -Atc "select count(*) from videos"`: exit code 0. Prints `0`.

### Notes
- During editing, shell-based in-place edits mangled line endings and literal `\n` characters; the affected files (config.py, main.py) were restored from git and rewritten with the file tool instead. Final files are LF-only, no BOM, ASCII-only, verified.
- `expected_part_length` computes the last part by calling `part_count`, so the last part returns `size_bytes - part_size * (part_number - 1)`.
- `video_to_out` and the route take the display name as `filename`; the multipart `ContentType` falls back to `application/octet-stream` while the row keeps `body.content_type` as given.
- Docker prints progress to stderr which makes PowerShell report a non-zero exit code; the actual exit code was confirmed with `docker compose ... > file; "exit=$LASTEXITCODE"` and was 0 for every command.
