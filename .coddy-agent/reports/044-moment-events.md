## Attempt 1

Status: DONE

### Files changed
- `backend/app/moments.py`: new module. Copied character for character from the spec the docstring, the imports, the constants block and the `Event` dataclass; then wrote the seven functions (`window_runs`, `loud_events`, `crowd_events`, `quote`, `speech_events`, `scene_events`, `find_events`) on top of them, each with a docstring in the project style. The inner `is_loud` and `is_crowd` predicates each carry a one-line docstring too, so the documentation test passes.
- `backend/tests/test_moment_events.py`: new test file, copied character for character from the spec.

### Commands run
- `docker compose build backend`: exit code 0.
- `docker compose run --rm backend pytest -q tests/test_moment_events.py tests/test_documentation.py`: exit code 0, last line `35 passed in 1.57s`.

### Review notes addressed
None (attempt 1).

### Notes
- `moments.py` is pure: no database, no files, no ffmpeg. Nothing in the application calls it yet; a later task groups the events into ranked candidates in the same module.
- Both new files were written with the file editing tool and then checked: LF endings, no byte-order mark, exactly one final newline (`bom=False cr=0 end=True` for both).
- Both acceptance commands were run exactly as the spec writes them, from the repository root, in order.
