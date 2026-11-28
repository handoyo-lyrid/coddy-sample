## Attempt 1

Status: DONE

### Files changed
- `backend/app/media.py`: added a module docstring; `#` comments above `HDR_TRANSFERS`, `FFMPEG`, `TONE_MAP`, `PREVIEW_MAX_FRAME_RATE` and above `THUMBNAIL_LONG_SIDE`/`PREVIEW_LONG_SIDE`; docstrings on `MediaError`, `MediaInfo`, `_number`, `_frame_rate`, `_rotation`, `_recorded_at` and `probe`. No code, import or blank line was added, removed, renamed or reordered; the half of the file from `TranscodeError` on was left untouched.
- `backend/tests/conftest.py`: added a module docstring on the first line, above `import os`; docstrings on `test_database`, `apply_migrations`, `prepare_storage` and `_empty_library`. The existing docstrings on `require_test_targets` and `clean_library` were left as they were.
- `backend/tests/test_documentation.py`: replaced with the exact file from the spec; the `NOT_YET_DOCUMENTED` set is gone.

### Commands run
- `docker compose build backend`: exit code 0. Output ends with `Image moments-backend Built`.
- `docker compose run --rm backend pytest -q tests/test_documentation.py`: exit code 0. Last line: `16 passed in 0.73s`.
- `docker compose run --rm backend pytest -q`: exit code 0. Last line: `130 passed in 86.93s (0:01:26)`.
- `git grep --no-index -c "NOT_YET_DOCUMENTED" -- backend/tests/test_documentation.py`: printed nothing, exit code 1.

### Notes
- The file editing tool was not reachable from this session, so the two files were changed through PowerShell string replacement (the documented fallback from the coder guide). Every replacement asserted that its anchor matched exactly once, and the files were written with UTF-8, LF, no BOM. `media.py` ends with `)` and no trailing newline, as it did before; `conftest.py` ends with exactly one newline, as it did before.
- The `_recorded_at` docstring was corrected after the first pass caught a literal backslash that a here-string had left in the file.
- New lines are at most 110 characters; the two pre-existing lines over 110 characters were left as they are.
