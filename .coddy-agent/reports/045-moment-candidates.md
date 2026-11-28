## Attempt 1

Status: DONE

### Files changed
- `backend/app/moments.py`: appended at the end, after `find_events`, the constants `GROUP_GAP_SECONDS`, `PAD_SECONDS`, `MIN_CANDIDATE_SECONDS`, `MAX_CANDIDATE_SECONDS`, `MAX_CANDIDATES`; the frozen dataclass `Candidate`; and the six functions `group_events`, `place`, `score_of`, `reason_of`, `candidate_of`, `build_candidates`. Nothing that was already in the file was changed.
- `backend/tests/test_moment_candidates.py`: created with exactly the content the spec gives.

### Commands run
- `docker compose build backend`: exit code 0 (Image moments-backend Built).
- `docker compose run --rm backend pytest -q tests/test_moment_candidates.py tests/test_moment_events.py tests/test_documentation.py`: `52 passed in 1.75s` (exit code 0).

### Notes
- The task spec gave `backend/tests/test_moment_candidates.py` complete; it was written exactly as given, LF endings, no BOM, one final newline.
- The `backend/app/moments.py` addition came through the shell because the file editing tool was not available to me this attempt; the guide's shell pattern was used for both files.
