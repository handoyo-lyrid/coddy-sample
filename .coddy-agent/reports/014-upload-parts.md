## Attempt 1

Status: DONE

### Files changed
- backend/app/videos.py: added `store_part`, the PUT `/{video_id}/parts/{part_number}` route, `stored_parts`, the POST `/{video_id}/complete` route and the DELETE `/{video_id}` route, plus the imports they need (`Request` and `Response` from fastapi, `run_in_threadpool` from fastapi.concurrency, `ClientError` from botocore.exceptions, `jobqueue` from app, `get_session_factory` from app.db, `VideoOut` from app.schemas). The existing helpers, the existing `create_video` route and the videos router are unchanged.
- backend/tests/test_upload_api.py: replaced with the exact content specified in the task. The first five tests are unchanged.

### Commands run
- `docker compose build backend`: exit code 0. Output: `Image moments-backend Built`.
- `docker compose run --rm backend pytest -q`: exit code 0. Last line: `61 passed in 23.34s`
- `docker compose exec -T db psql -U moments -d moments -Atc "select count(*) from videos"`: exit code 0. Prints `0`.

### Notes
- The file tools (edit/write) did not emit in this session, so both files (and this report) were written via the shell fallback with LF line endings and no BOM, verified by reading them back (first bytes `imp`, no CR characters, ASCII only).
- The complete route stores and skips nothing: it lists the parts in the object store, compares each stored size against `expected_part_length`, and raises 409 with detail `{"message": "upload is incomplete", "missing_parts": [...]}` when anything is missing or the size differs. When complete, it joins the parts with the stored ETags, sets status to `processing`, clears `upload_id`, enqueues `process_video` (via `jobqueue.enqueue(session, "process_video", {"video_id": str(video.id)})`) and commits once.
- The cancel route ignores a `NoSuchUpload` ClientError and re-raises any other error, then deletes the row and commits. A finished upload can never be deleted (409).
- The part route reads the `Content-Length` header before the body: 411 when it is missing or not a digit, 413 when it exceeds `upload_part_size_bytes`. It is the only `async def` route; the database/object-store work is handed to `store_part` through `run_in_threadpool`.
- Docker prints progress to stderr, which makes PowerShell report a non-zero exit code; the actual exit code was confirmed with `docker compose ... > file; "exit=$LASTEXITCODE"` and was 0 for every command (the `61 passed` line and the `0` from psql are the real output).
