## Attempt 1

Status: DONE

### Files changed
- backend/app/models.py: replaced with the spec's content. Adds `Computed` and `TSVECTOR` imports, three columns and a `ck_videos_analysis_status` check constraint to `Video`, and the `Moment` and `TranscriptSegment` classes.
- backend/migrations/versions/0004_create_moments.py: created. Adds the three analysis columns and the check constraint to `videos`, creates `moments` and `transcript_segments` with their indexes, and drops them in `downgrade()`.
- backend/tests/conftest.py: replaced `_empty_library`'s docstring and added `DELETE FROM moments` and `DELETE FROM transcript_segments` before the clips and videos deletes; the rest of the file is unchanged.
- backend/tests/test_moment_model.py: created, with the spec's content.

### Commands run
- `docker compose build backend`: exit 0 (`Image moments-backend Built`).
- `docker compose run --rm backend pytest -q tests/test_moment_model.py tests/test_models.py tests/test_migrations.py tests/test_clip_model.py`: `43 passed in 1.80s`.

### Notes
Nothing else changed. The `_empty_library` function keeps its original `client = get_s3_client()` tail untouched; only the docstring and the two added DELETE lines changed, matching the spec.
