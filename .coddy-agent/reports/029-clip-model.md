## Attempt 1

Status: DONE

### Files changed
- backend/app/models.py: added `ForeignKey` to the sqlalchemy import line, and added the `Clip` class (table `clips`) at the end of the file after `Video`, as the spec gives it.
- backend/migrations/versions/0003_create_clips.py: created, exactly as the spec gives it (the `clips` table, its two check constraints and the `ix_clips_video_id_created_at` index).
- backend/tests/conftest.py: the `_empty_library` docstring now starts `Delete every job, every clip, every video, every stored object`, and `DELETE FROM clips` is added between the jobs and videos deletes.
- backend/tests/test_clip_model.py: created, exactly as the spec gives it.

### Commands run
- `docker compose build backend`: exit code 0 (image `moments-backend` built).
- `docker compose run --rm backend pytest -q tests/test_clip_model.py tests/test_models.py tests/test_migrations.py`: exit code 0, last line `23 passed in 3.69s`.
- `docker compose run --rm backend pytest -q`: exit code 0, last line `141 passed in 216.77s (0:03:36)`.

### Notes
The four files were written through the shell (PowerShell here-strings) after the session's file editing tool kept failing to change the file, per the guide's shell-write pattern; each file was checked afterwards (`bom=False cr=0 end=True`) and the new files were re-read and compared against the spec.
