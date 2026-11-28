# 025: Document the data modules and the job 1 frontend files

## Goal
Three more backend modules get their documentation: `jobqueue.py`, `models.py` and `schemas.py`. They are then taken out of the list of files the documentation test skips. Two frontend files written before the project had a documentation rule, `health.ts` and `main.tsx`, get their comments too. The code itself does not change: after this task everything behaves exactly as before.

## Context
- Whoever continues this project has only what is on the page. A docstring says what the thing is for and, where the code alone does not show it, why it is the way it is. The facts and reasons for each item are given below; put them into the documentation in your own plain words.
- Follow "Documentation style" in the coder guide. For Python imitate `backend/app/db.py`; for TypeScript imitate `frontend/src/videos.ts`.
- `backend/tests/test_documentation.py` fails for every module, class and function without a docstring, except in the files named in its set `NOT_YET_DOCUMENTED`.
- **Only docstrings and comments may be added** to the five source files. Do not change, add, remove, rename or reorder any code, import or blank line between statements. The supervisor compares the code with all documentation removed, before and after; any difference fails the task.

## Files

### Change `backend/app/jobqueue.py`

| Where | What to add |
|---|---|
| Module | Docstring: the job queue. Background jobs are rows in the `jobs` table of the database. |
| `RETRY_DELAY_SECONDS` | A `#` comment on the line above: a failed job waits this many seconds, times the number of attempts made so far, before it is tried again (30 seconds after the first failure, 60 after the second). |
| `MAX_ERROR_LENGTH` | A `#` comment on the line above: a job's last error is cut to this many characters, so a long error text cannot fill the table. |
| `enqueue` | Docstring: add a job of the given kind, with a JSON payload, to the queue and return it. It does not commit. The caller commits, so the job appears in the same transaction as the change that caused it (a video becomes `processing` and its job exists, or neither). |
| `claim` | Docstring: take the oldest queued job that is due, mark it `running` for the named worker, count the attempt, commit, and return it. Return None when no job is due. `FOR UPDATE SKIP LOCKED` lets several workers claim at the same moment without taking the same job and without waiting for each other. |
| `succeed` | Docstring: mark the job `succeeded`, clear its lock and its last error, and commit. |
| `fail` | Docstring: record the error and release the job, then commit. With `retry` true and attempts left, the job goes back to `queued` and is due again after `RETRY_DELAY_SECONDS` times the attempts made; otherwise it is `failed` for good. Return the job's new status, `"queued"` or `"failed"`. |
| `requeue_running` | Docstring: put every `running` job back into the queue, commit, and return how many there were. The worker calls it when it starts: there is one worker, so a job still marked `running` at that moment was left behind by a worker that died. |

### Change `backend/app/models.py`

| Where | What the docstring must say |
|---|---|
| Module | The database tables as SQLAlchemy models. A change here needs a migration in `backend/migrations/versions/`. |
| class `Base` | The base class that all models share. |
| class `Job` | One background job (table `jobs`). `kind` names the handler that runs it and `payload` is the handler's JSON argument. `status` is `queued`, `running`, `succeeded` or `failed`. `attempts` counts how often it was started and `max_attempts` limits that. `run_after` is the earliest time it may run, which is how a retry is delayed. `locked_at` and `locked_by` say when and by which worker it was taken. `last_error` is the text of the last failure. |
| class `Video` | One uploaded video (table `videos`). `status` goes from `uploading` to `processing` and then to `ready` or `failed`. `original_key` is the object key of the original file, which is never changed or deleted. `upload_id` is the storage's multipart upload id while the upload runs and null afterwards; `part_size` is the size of the upload's parts, fixed when the upload starts. `duration_seconds`, `width`, `height`, `rotation`, `video_codec`, `has_audio`, `is_hdr` and `recorded_at` are read from the file during processing and are null before; `width` and `height` are the picture as it is shown, with the rotation already applied. `thumbnail_key` and `preview_key` are the object keys of the generated files, null until the video is ready. `error` says why processing failed. |

### Change `backend/app/schemas.py`

| Where | What the docstring must say |
|---|---|
| Module | The JSON shapes of the videos API: request and response bodies. |
| class `VideoCreate` | The body of `POST /api/videos`: the file's name, its size in bytes (at least 1), and its content type when the browser knows one. |
| class `VideoOut` | A video as the API returns it. It carries what a client needs and no storage keys. The fields read from the file are null until the video has been processed; `width` and `height` are the picture as it is shown. `error` is only set for a failed video. `thumbnail_url` and `preview_url` are paths under `/api/videos/` and are only set for a ready video. |
| class `VideoList` | One page of the library: the videos on it, and the number of videos in the whole library. |
| class `UploadStarted` | The answer to `POST /api/videos`: the new video, the size of one part in bytes, and how many parts the client must send. |
| `video_to_out` | Convert a database row into the shape the API returns. The two URLs are set only when the video is ready and the file exists, so a client never gets a link that would answer 404. |

### Change `backend/tests/test_documentation.py`
Remove these three lines from the set `NOT_YET_DOCUMENTED`, and change nothing else in the file:

```python
    "app/jobqueue.py",
    "app/models.py",
    "app/schemas.py",
```

The set then holds four names: `"app/media.py"`, `"app/videos.py"`, `"tests/clips.py"` and `"tests/conftest.py"`.

### Change `frontend/src/health.ts`

| Where | What the comment must say |
|---|---|
| Top of the file | A `//` comment: reads the backend's health check and turns it into the rows the status view shows. |
| type `CheckState` | `/** */`: `ok` means reachable, `error` means the check failed, `unknown` means it could not be asked, because the backend itself did not answer or its answer did not mention it. |
| interface `StatusRow` | `/** */`: one row of the status view. `detail` is the reason for an error (the backend reports the name of the exception class; for the backend itself it is `unreachable`) and null otherwise. |
| function `unreachableRows` | `/** */`: the rows shown when the backend cannot be reached or its answer cannot be understood: the backend is an error, and the other two are unknown, because only the backend can tell. |
| function `checkRow` | `/** */`: turn one entry of the answer's `checks` into a row. Anything that does not have the expected shape gives `unknown`. |
| function `loadStatus` | `/** */`: fetch `/api/health` and return the three rows. It never throws: every failure gives the unreachable rows. It reads the body whatever the HTTP status is, because the backend answers 503 with a normal body when a check fails. |

### Change `frontend/src/main.tsx`
Add a `//` comment at the top of the file: the entry point, which mounts the `App` component into the `#root` element of `index.html`. Change nothing else.

## Constraints
- Python 3.13, TypeScript 7. No new dependencies.
- Lines are at most 110 characters long in the Python files. `backend/app/models.py` already has longer code lines; leave them as they are.
- Do not create or change any file other than the six named above and your report.
- Do not copy any value from `.env.example` into a docstring.
- When you finish there must be no `frontend/node_modules` and no `frontend/dist` folder on the host.

## Settings
- runMinutes: 9
- reason: this machine has no dispatcher, so the supervisor starts the coder in the foreground, and its tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order.

- `docker compose build backend`: exit code 0.
- `docker compose run --rm backend pytest -q tests/test_documentation.py`: exit code 0, and the last line of the output contains `12 passed`. (With the three names removed from the set and the modules not yet documented, it reports 3 failed.)
- `docker compose run --rm backend pytest -q`: exit code 0, and the last line of the output contains `126 passed`. (Before this task it reports `123 passed`.)
- `docker compose build frontend-test`: exit code 0.
- `docker compose run --rm frontend-test`: exit code 0, and the output contains `53 passed`.
- `docker compose run --rm frontend-test npm run typecheck`: exit code 0.
