## Attempt 1

Status: DONE

### Files changed
- backend/app/jobqueue.py: created. Holds `RETRY_DELAY_SECONDS = 30` and `MAX_ERROR_LENGTH = 2000` and the `enqueue`, `claim`, `succeed`, `fail` and `requeue_running` functions.
- backend/tests/test_jobqueue.py: created, exactly as specified.

### Commands run
- `docker compose build backend`: exit code 0. Image moments-backend built.
- `docker compose run --rm backend pytest -q`: exit code 0. Last line: `45 passed in 16.39s`
- `docker compose exec -T db psql -U moments -d moments -Atc "select count(*) from jobs"`: prints `0`

### Notes
- `claim` uses `.with_for_update(skip_locked=True)` on the `select`, commits, and rolls back when nothing is queued.
- `requeue_running` uses a single `update(Job)` statement and returns the result row count.
