## Attempt 1

Status: DONE

### Files changed
- `backend/app/models.py`: created. Declarative `Base`, `Job` and `Video` mapped models, exactly as specified.
- `backend/migrations/versions/0002_create_videos.py`: created. `upgrade()` creates the `videos` table (columns in the spec's order, with the `ck_videos_status` check constraint) and the `ix_videos_created_at` index; `downgrade()` drops the index then the table.
- `backend/app/db.py`: added `get_session_factory()` (lru_cached) and `get_session()` (generator, closes in `finally`), plus the `Iterator`/`Session`/`sessionmaker` imports. Nothing existing was changed.
- `backend/tests/test_migrations.py`: in `test_database_is_at_head` only, replaced the hard-coded `"0001"` assertion with a comparison against the current head, and added the `Config` and `ScriptDirectory` imports. Nothing else changed.
- `backend/tests/test_models.py`: created, exactly as specified.

### Commands run
- `docker compose build backend`: exit 0 (`Image moments-backend Built`).
- `docker compose run --rm backend pytest -q`: `32 passed in 16.64s` (last line `32 passed in 16.64s`).
- `docker compose run --rm backend alembic downgrade 0001`: exit 0.
- `docker compose run --rm backend alembic upgrade head`: exit 0.
- `docker compose run --rm backend alembic current`: output `0002 (head)`.

### Notes
None. The migration matched the models on the first try; the `test_models_match_the_migrated_database` comparison passed with no differences. The downgrade/upgrade cycle was clean and the database was left at head (`0002`).
