## Attempt 1

Status: DONE

### Files changed
- `backend/app/config.py`: module docstring; docstrings for `Settings`, `database_url` and `get_settings`
- `backend/app/db.py`: module docstring; docstrings for `get_engine`, `check_database`, `get_session_factory` and `get_session`
- `backend/app/storage.py`: module docstring; docstrings for `get_s3_client`, `ensure_bucket` and `check_storage`
- `backend/app/health.py`: module docstring; `#` comment above the `CHECKS` constant and a docstring for `run_checks`
- `backend/app/main.py`: module docstring; docstrings for `lifespan` and `get_health`
- `backend/tests/test_documentation.py`: new test, written character for character as the spec gives it

No code, imports, blank lines or other files were changed; only docstrings and one comment were added.

### Commands run
- `docker compose build backend`: exit code 0 (image `moments-backend` built)
- `docker compose run --rm backend pytest -q tests/test_documentation.py`: exit code 0, output ends with `9 passed in 0.77s`
- `docker compose run --rm backend pytest -q`: exit code 0, output ends with `123 passed in 91.25s (0:01:31)`

### Notes
- This task has no review notes (attempt 1).
- Files were written with the shell patterns from the coder guide (LF line endings, no byte-order mark; verified with the byte check after each write), because this environment has no file-edit tool.
- `backend/tests/test_documentation.py` is exactly what the spec gives it; two of its lines (29 and 41 of the file, 114 and 119 characters) are longer than the 110-character limit in the spec, but the spec says "Exactly this content", so it was kept as given.
