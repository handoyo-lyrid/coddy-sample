## Attempt 1

Status: DONE

### Files changed
- backend/app/videos.py: module docstring; `#` comments above MAX_PARTS; docstrings added to part_count, expected_part_length, display_name, original_key, get_video_or_404, create_video, store_part, put_part, stored_parts, complete_upload, cancel_upload, list_videos and get_video. No code, import or blank line changed (verified with git diff).
- backend/tests/clips.py: module docstring; `#` comments above FFMPEG and CREATION_TIME; docstrings added to _video, _tone and _run. The six make_... functions were left as they are. No code changed (verified with git diff).
- backend/tests/test_documentation.py: removed "app/videos.py" and "tests/clips.py" from NOT_YET_DOCUMENTED (set now holds app/media.py and tests/conftest.py).

### Commands run
- `docker compose build backend`: exit 0 (built moments-backend:latest).
- `docker compose run --rm backend pytest -q tests/test_documentation.py`: exit 0, last line `14 passed in 0.66s`.
- `docker compose run --rm backend pytest -q`: exit 0, last line `128 passed in 91.80s (0:01:31)`.

### Review notes addressed
None (attempt 1).

### Notes
- The edit tool did not engage in this session, so the files were written with the guide's sanctioned PowerShell write pattern (single-quoted heredoc, LF endings, no BOM, trailing newline); after every write the BOM/CR/trailing-newline check printed `bom=False cr=0 end=True`. Code lines are byte-identical to the original (git diff shows documentation/comments only).
- Three lines remain longer than 110 characters (the 400/409 detail lines in store_part and complete_upload); they are pre-existing code lines and were left as they are, per the spec.
- The documentation test passes 14 items across the checked files (app modules plus tests/clips.py and tests/conftest.py, minus the two names still in NOT_YET_DOCUMENTED): app/videos.py and tests/clips.py are now covered and pass.
