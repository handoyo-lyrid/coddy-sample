## Attempt 1

Status: DONE

### Files changed
- `backend/app/delivery.py` (new): `CHUNK_BYTES`, `parse_range`, `chunks`, `stream_object`, and two routes (`GET /api/videos/{id}/thumbnail`, `GET /api/videos/{id}/preview`) that stream a ready video's thumbnail/preview from the object store in 256 KB chunks with HTTP byte-range support.
- `backend/app/main.py`: added `from app.delivery import router as delivery_router` and `app.include_router(delivery_router)` directly after the `videos_router` include.
- `backend/tests/test_delivery.py` (new): the test file exactly as specified in the task.

### Commands run
- `docker compose build backend`: exit code 0 (image `moments-backend` built; only `COPY . .` and `useradd` ran, the rest were cached).
- `docker compose run --rm backend pytest -q`: exit code 0. Last lines:
  - `........................................................................ [ 64%]`
  - `........................................................................ [100%]`
  - `111 passed in 91.71s (0:01:31)`

### Notes
- All three acceptance commands were run as specified; no other files were touched. The existing `videos.py`, `schemas.py`, `processing.py`, `worker.py`, `media.py`, `storage.py` and `db.py` are unchanged.
- The new routes use plain `def` handlers and stream via `StreamingResponse` on a generator that closes the botocore body in a `finally` block, so no whole object is read into memory.
- `parse_range` implements the spec order exactly: `None`/empty header and anything not matching `bytes=<start>-<end>` (or with both groups empty) mean "send the whole file"; a suffix range is served as the last n bytes (416 when `n == 0` or the object is empty); otherwise `start >= size` or `start > end` after clamping the end to the file size means 416 with `Content-Range: bytes */<size>`.
- One shell note: the files are LF with no BOM, verified by checking bytes after writing.
