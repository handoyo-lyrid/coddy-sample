## Attempt 1

Status: DONE

### Files changed
- `backend/app/processing.py`: new module docstring; import block now includes `dataclasses`, `logging`, `delete`, `Moment`, `TranscriptSegment`, `build_candidates`/`find_events`, the `SoundWindow`/signal readers, `Transcript`/`model_available`/`transcribe_sound` and `jobqueue`; added `MAX_ANALYSIS_ERROR_LENGTH`, `ANALYSIS_SECONDS_PER_SECOND`, `ANALYSIS_MIN_TIMEOUT_SECONDS` and the `moments.processing` logger; `original_url` now builds on a new `presigned_url(key)`; `process_video` queues `analyse_video` and sets `analysis_status = "queued"` in the same transaction as the video becomes ready; added `analyse_video` and `analyse_video_failed` (both registered in `HANDLERS` and `FAILURE_HANDLERS`).
- `backend/tests/test_processing.py`: the library test now expects the analysis job to be queued after processing (and no longer runs the worker expecting nothing left); also asserts `analysis_status == "queued"`.
- `backend/tests/test_clip_export.py`: the `ready_video` helper documents that the analysis job is removed from the queue, and deletes it so the export is the next job the worker takes.
- `backend/tests/test_analysis.py`: new file, copied exactly as the spec gives it (the analysis job's tests).

### Commands run
- `docker compose build backend`: exit code 0 (build output ends with `Image moments-backend Built`).
- `docker compose run --rm backend pytest -q tests/test_analysis.py tests/test_processing.py tests/test_clip_export.py tests/test_documentation.py`: exit code 0 (`$LASTEXITCODE` is 0; the first run printed a PowerShell `NativeCommandError` because docker compose writes container status lines to stderr, but the exit code itself was 0). Last line of the output: `41 passed in 122.87s (0:02:02)`.

### Notes
- The edit tool did not change files reliably on this machine, so edits were made through the shell using the patterns in `.coddy-agent/CODER-GUIDE.md` (PowerShell here-strings, UTF8 without BOM, LF endings). Every touched file was checked: `bom=False cr=0 end=True`.
- `test_analysis.py` contains long lines (up to ~135 characters) exactly as the spec gives it; the spec says these are kept as given.
- One caveat worth knowing: `docker compose build backend` printed `CACHED` for the `COPY . .` layer, which would look suspicious. I verified what is actually inside the built image (`docker compose run --rm backend head -5 app/processing.py` and `grep`) and confirmed the new code is there, so the build is fine.
- Nothing else was changed: `backend/app/worker.py`, `moments.py`, `signals.py` and `speech.py` are untouched, and no other test or source file was edited.
