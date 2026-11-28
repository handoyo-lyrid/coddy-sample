## Attempt 1

Status: DONE

### Files changed
- `backend/app/jobqueue.py`: module docstring; `#` comments above `RETRY_DELAY_SECONDS` and `MAX_ERROR_LENGTH`; docstrings for `enqueue`, `claim`, `succeed`, `fail` and `requeue_running`
- `backend/app/models.py`: module docstring; docstrings for `Base`, `Job` and `Video`
- `backend/app/schemas.py`: module docstring; docstrings for `VideoCreate`, `VideoOut`, `VideoList`, `UploadStarted` and `video_to_out`
- `backend/tests/test_documentation.py`: removed `app/jobqueue.py`, `app/models.py` and `app/schemas.py` from `NOT_YET_DOCUMENTED`; the set now holds `app/media.py`, `app/videos.py`, `tests/clips.py` and `tests/conftest.py`
- `frontend/src/health.ts`: `//` comment at the top; `/** ... */` comments above `CheckState`, `StatusRow`, `unreachableRows`, `checkRow` and `loadStatus`
- `frontend/src/main.tsx`: `//` comment at the top

No code, imports, blank lines or other files were changed; only docstrings and comments were added. The two `updated_at` lines and the `sqlalchemy` import in `backend/app/models.py` are pre-existing long code lines, left as they are.

### Commands run
- `docker compose build backend`: exit code 0 (image `moments-backend` built)
- `docker compose run --rm backend pytest -q tests/test_documentation.py`: exit code 0, output ends with `12 passed in 0.68s`
- `docker compose run --rm backend pytest -q`: exit code 0, output ends with `126 passed in 92.81s (0:01:32)`
- `docker compose build frontend-test`: exit code 0 (image `moments-frontend-test` built)
- `docker compose run --rm frontend-test`: exit code 0, output contains `53 passed`
- `docker compose run --rm frontend-test npm run typecheck`: exit code 0 (no errors)

### Review notes addressed
None (attempt 1).

### Notes
- This task has no review notes (attempt 1).
- Files were written with the shell patterns from the coder guide (LF line endings, no byte-order mark, exactly one trailing newline; verified with the byte check after each write). During the work the heredoc pattern mangled `frontend/src/health.ts` once; the file was then rewritten from the original content and verified line by line. The final check confirmed the file matches the original code with only added documentation.
- `frontend/node_modules` and `frontend/dist` do not exist on the host.
