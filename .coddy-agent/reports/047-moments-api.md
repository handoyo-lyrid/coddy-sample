## Attempt 1

Status: DONE

### Files changed
- backend/app/schemas.py: new module docstring and imports (Literal, Moment); VideoOut gains `analysis_status` and `analysis_error` with its docstring extended; video_to_out returns the two new fields; SignalOut, MomentOut, VideoMoments, MomentUpdate, MomentAccept, AcceptedMoment and moment_to_out added at the end
- backend/app/clips.py: create_clip replaced by checked_range, new_clip and the route that uses them (same behaviour and error texts)
- backend/app/moment_routes.py: new router module with list_moments, start_analysis, update_moment and accept_moment, and the get_video_or_404 and get_open_moment_or_error helpers
- backend/app/main.py: imports and includes the moment router
- backend/tests/test_library_api.py: test_a_video_that_is_not_ready_has_no_media_urls expects the two new keys
- backend/tests/test_moments_api.py: new, exactly as the spec gives it

### Commands run
- `docker compose build backend`: exit code 0, last line `Image moments-backend Built`
- `docker compose run --rm backend pytest -q tests/test_moments_api.py tests/test_clips_api.py tests/test_library_api.py tests/test_documentation.py`: exit code 0, last line `85 passed in 9.18s`

### Notes
- The spec gave no instructions on the docstrings of the new routes and helpers; they follow the style of backend/app/clips.py (one summary sentence, then one Raises sentence per error).
- The write tool was used instead of the editing tool for the larger file edits, after the editing tool was not usable in this session. All files keep LF line endings, no byte-order mark and one final newline.
