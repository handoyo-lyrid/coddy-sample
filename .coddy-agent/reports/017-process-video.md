## Attempt 1

Status: DONE

### Files changed
- `backend/app/processing.py`: new. Job handlers that turn an uploaded video into a library entry: `original_url()` (presigned URL for the original, valid for `PRESIGN_SECONDS`), `process_video()` (probe, thumbnail + preview in a temp folder, upload both to the bucket, copy facts onto the video, mark `ready`, commit), `process_video_failed()` (mark the video `failed` with the first 500 characters of the message, commit), and the `HANDLERS` / `FAILURE_HANDLERS` dictionaries.
- `backend/app/worker.py`: new. `give_up()`, `run_once()` (claim, dispatch to `processing.HANDLERS`, MediaError → no-retry fail + failure handler, other errors → retry fail with the job left for the next attempt, otherwise succeed, log one line per job), `run_forever()` (requeue stranded jobs, then loop one job per session until `stop`), and `main()` (`SIGTERM`/`SIGINT` → set `stop`, run forever).
- `backend/tests/test_processing.py`: new, exactly as given in the spec.

### Commands run
- `docker compose build backend`: exit 0. `Image moments-backend Built`.
- `docker compose run --rm backend pytest -q`: exit 0. Last line: `91 passed in 90.39s (0:01:30)`.
- `docker compose run --rm backend python -c "import app.worker, app.processing; print(sorted(app.processing.HANDLERS))"`: exit 0, prints `['process_video']`.

### Notes
- The media functions are called by module-global name (`make_thumbnail`, `make_preview`, `probe`) and `HANDLERS` / `FAILURE_HANDLERS` are read at each job, so the tests can monkeypatch them.
- `process_video` deliberately does not catch exceptions; the worker decides what each error means.
