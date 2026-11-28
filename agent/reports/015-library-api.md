## Attempt 1

Status: DONE

### Files changed
- backend/app/schemas.py: added `VideoList(BaseModel)` (`items: list[VideoOut]`, `total: int`) directly before `class UploadStarted`. Nothing else in the file changed.
- backend/app/videos.py: added two routes at the end of the file (both plain `def`): `GET /api/videos` (list, with `limit` query param default 50, `ge=1`, `le=200`, `offset` default 0, `ge=0`) and `GET /api/videos/{video_id}` (single read). Imports: `Query` from fastapi, `func` and `select` from sqlalchemy, `VideoList` from app.schemas. No existing route, helper or import was changed.
- backend/tests/test_library_api.py: created with the exact content specified in the task. Not changed after creation.

### Commands run
- `docker compose build backend`: exit code 0. Output ends with ` Image moments-backend Built ` and `EXIT: 0`.
- `docker compose run --rm backend pytest -q`: exit code 0. Last line: `72 passed in 21.20s`
- `docker compose exec -T db psql -U moments -d moments -Atc "select count(*) from videos"`: exit code 0. Prints `0`.

### Notes
- The list route counts all rows in `videos` in the database (`select(func.count()).select_from(Video)`), orders the page by `created_at` descending then `id` ascending, and applies `.limit(limit).offset(offset)` in the query. `total` is the count of all videos, not the page.
- The read route returns `video_to_out(get_video_or_404(session, video_id))`, which yields `thumbnail_url`/`preview_url` only for ready videos with the keys set.
- The file tools (edit/write) did not emit in this session, so `schemas.py`, `videos.py`, the test file and this report were written via the shell fallback with LF line endings and no BOM, verified by reading them back (no BOM, no CR characters, ASCII only, single trailing LF).
- Docker prints progress to stderr, which makes PowerShell report a non-zero exit code; the actual exit code was confirmed via `$LASTEXITCODE` after the pipeline (the `72 passed` line and the `0` from psql are the real output).
