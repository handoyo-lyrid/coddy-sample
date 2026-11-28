## Attempt 1

Status: DONE

### Files changed
- backend/app/schemas.py: added `SearchHit` and `SearchResults` at the end of the file (two empty lines before it), exactly as the spec gives.
- backend/app/search.py: created. One route `GET /api/search` under the `/api` prefix: reads the query with the websearch rules, counts all matches, returns the best `limit` matches with the video's id and file name, `start_seconds`/`end_seconds` and the text, ordered by ts_rank, then video `created_at`, then segment start. Raises 422 when the trimmed query is empty.
- backend/app/main.py: imported `search_router` after `moment_router` and included it after `moment_router`. Nothing else changed.
- backend/tests/test_search_api.py: created, exactly the content the spec gives (verified byte for byte against the spec).

### Commands run
- `docker compose build backend`: exit code 0.
- `docker compose run --rm backend pytest -q tests/test_search_api.py tests/test_documentation.py`: exit code 0, last line `36 passed in 3.54s`.

### Review notes addressed
Not applicable (first attempt).

### Notes
The file edits for `backend/app/schemas.py`, `backend/app/main.py` and this report were made through the shell (the patterns in the guide); `backend/app/search.py` and `backend/tests/test_search_api.py` were made with the editor tool. All files verified LF-only, no BOM, and one final newline.
