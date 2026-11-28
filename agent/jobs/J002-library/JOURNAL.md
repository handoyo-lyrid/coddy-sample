# Journal: J002 Library: upload and browse

Append-only. One entry per checkpoint.

## 2026-11-28T03:31Z  S-20261128-0323
- Did: the owner said in the conversation: "create main from the job branch and start job 2". Created `main` at 6bd78f6 from `job/J001-foundation` (a G11 action, granted directly by the owner for this once; not pushed). Created `job/J002-library` from `main`. Opened job J002. Checked the facts the design rests on in scratch (see Learned), then recorded decisions 13 to 18 and the task list.
- Learned:
  - `apt-get install ffmpeg` in the backend image gives ffmpeg 7.1.5 with libx264, libx265, aac, zscale and tonemap. The image grows from 340 MB to 967 MB; the install took about 3 minutes.
  - Test clips can be generated with `testsrc2` and `sine`. Phone-style: encode HEVC with a `select` filter and `-fps_mode vfr` (ffprobe then shows `r_frame_rate` 30/1 but `avg_frame_rate` 2160/89), then remux with `-display_rotation 90 -i in.mov -c copy` to add the rotation; ffprobe reports it as `side_data_list[].rotation` = 90, not as a `rotate` tag. HDR: libx265 needs the colour tags in `-x265-params colorprim=bt2020:transfer=arib-std-b67:colormatrix=bt2020nc`; the plain `-color_trc` options alone leave the stream untagged, and zscale then fails with "no path between colorspaces".
  - ffprobe on a text file named `.mp4` exits non-zero with "moov atom not found" and prints an empty JSON object.
  - RustFS multipart facts: decision 13. Presigned URLs carry the host `storage:9000`, which ffmpeg in a container on the Compose network can read.
- Next: write the spec for task 010 (ffmpeg in the image, `probe()`, generated test clips).

## 2026-11-28T03:37Z  S-20261128-0323
- Did: built the backend image with ffmpeg in scratch from the exact Dockerfile of the spec (244 seconds; the coder's build should now reuse the cached layer) and ran a throwaway reference `media.py` with the planned clip generators and tests: 25 backend tests pass (18 existing, 7 new). Wrote the spec for task 010: Dockerfile, clip generators and test file given complete; `media.py` specified by behaviour for the coder to write.
- Learned: `from tests.clips import ...` works with `pythonpath = .` and no `tests/__init__.py`. Generating the four clips and probing them adds about 12 seconds to the backend test run.
- Next: dispatch task 010 attempt 1.

## 2026-11-28T03:41Z  S-20261128-0323
- Did: dispatched task 010 attempt 1 (coder-default, session ses_coddy010mediaprobe, 137 seconds, exit 0). Report: DONE. Reviewed the whole diff: only the four files the spec named; the Dockerfile and the two test files are byte-identical to the spec; no byte-order marks. `media.py` is the coder's own: argument list without a shell, the timeout, the three error messages, rotation from side data then tag, swap for 90 and 270, attached pictures skipped. Reran the three acceptance commands: build exit 0, `ffmpeg version 7.1.5`, 25 passed. Accepted task 010.
- Learned: the cached ffmpeg layer from the scratch build was reused, so the coder's build was quick. The coder noted that a video stream without `width`, `height` or `codec_name` would raise `KeyError`; ffprobe always reports these for a video stream, and the processing job will treat any unexpected error as a retryable failure, so this is left as it is.
- Next: merge task 010. Set up a second copy of the repository in scratch under another Compose project name, so that reference code can be tried against its own database. Then the spec for task 011 (models, `videos` migration, sessions).

## 2026-11-28T03:44Z  S-20261128-0323
- Did: merged task 010 into the job branch (4f439d8). Made a second copy of the repository in scratch (`ref`, Compose project `momentsref`) with its own database and object store, and tried reference models, the `videos` migration, the session helpers and their tests there: 32 backend tests pass, and `alembic.autogenerate.compare_metadata` reports no difference between the models and the migrated database for both tables. Downgrade to 0001 and upgrade again work. Wrote the spec for task 011: `models.py` and `test_models.py` given complete, the migration and the session helpers for the coder to write.
- Learned: `compare_metadata` is quiet about the existing `jobs` table as modelled (identity column, JSONB, check constraint, index), so it works as a drift guard. The existing test that expected revision `0001` now asks Alembic for the current head, a change the spec makes explicitly.
- Next: dispatch task 011-video-model attempt 1.

## 2026-11-28T03:48Z  S-20261128-0323
- Did: dispatched task 011 attempt 1 (coder-default, session ses_coddy011videomodel, 140 seconds, exit 0). Report: DONE. Reviewed the whole diff: only the five files the spec named; `models.py` and `test_models.py` are identical to the spec; the migration and the session helpers the coder wrote are the same as the reference tried in scratch; in `test_migrations.py` only the one assertion and its two imports changed (the imports sit above the others, which is harmless). No byte-order marks. Reran the five acceptance commands: build exit 0, 32 passed, downgrade to 0001 and upgrade to head exit 0, `0002 (head)`. Accepted task 011.
- Learned: nothing new.
- Next: merge task 011, try the job queue functions in the scratch copy, write the spec for task 012.

## 2026-11-28T03:49Z  S-20261128-0323
- Did: merged task 011 into the job branch (ed7d642). Tried reference queue functions and their tests in the scratch copy: 45 backend tests pass (32 existing, 13 new), including one where a row locked by another transaction is skipped. Wrote the spec for task 012: the test file given complete, the five functions specified by behaviour, with who commits stated for each.
- Learned: decided that `enqueue` leaves the commit to its caller (so a video and its job are written together) while `claim`, `succeed`, `fail` and `requeue_running` commit themselves. Tests that commit rows clean the `jobs` table before and after each test.
- Next: dispatch task 012-job-queue attempt 1.

## 2026-11-28T03:52Z  S-20261128-0323
- Did: dispatched task 012 attempt 1 (coder-default, session ses_coddy012jobqueue, 68 seconds, exit 0). Report: DONE. Reviewed: only `jobqueue.py`, the test file and the report changed; the test file is identical to the spec; `jobqueue.py` uses `with_for_update(skip_locked=True)`, commits where the spec says and nowhere else, and has no raw SQL. Reran the three acceptance commands: build exit 0, 45 passed, `jobs` empty afterwards. Accepted task 012.
- Learned: nothing new.
- Next: merge task 012, try the upload API in the scratch copy, write the spec for task 013.

## 2026-11-28T03:54Z  S-20261128-0323
- Did: merged task 012 into the job branch (4a9fa39). Tried a reference version of the whole upload API (create, parts, complete, cancel) with 16 tests in the scratch copy: 61 backend tests pass. It came to about 200 lines for the coder to write, above the size rule S5, so it is split: task 013 starts an upload (`POST /api/videos`, the schemas, the shared `clean_library` test fixture), task 014 adds parts, completion and cancel. The task table in `JOB.md` is renumbered for tasks not yet specified; the job now has 13 tasks. Wrote the spec for task 013: `schemas.py`, `conftest.py` and the test file given complete; `videos.py` specified by behaviour with fixed helper names that task 014 reuses.
- Learned: facts confirmed in the scratch run: a pydantic settings object can be changed for one test with `monkeypatch.setattr(get_settings(), "upload_part_size_bytes", ...)`; the part handler can stay small by checking `Content-Length` first, reading the body in an `async def` handler and doing the database and store work in `run_in_threadpool`; `get_paginator("list_parts")` works against RustFS; an `HTTPException` may carry a dictionary as `detail`.
- Next: dispatch task 013-upload-start attempt 1.

## 2026-11-28T03:59Z  S-20261128-0323
- Did: dispatched task 013 attempt 1 (coder-default, session ses_coddy013uploadstart, 167 seconds, exit 0). Report: DONE. Reviewed the whole diff: only the six files the spec named; `schemas.py`, `conftest.py` and the test file are identical to the spec; `config.py` and `main.py` changed by exactly the lines asked for; `videos.py` is the coder's own, with the five helpers under the fixed names and the one route. No byte-order marks. Reran the three acceptance commands: build exit 0, 54 passed, `videos` empty afterwards. Accepted task 013.
- Learned: the coder said it mangled two tracked files with a shell edit and restored them from git before redoing the edits with its file tool. Its rules (C6) tell it to leave git alone; here it only undid its own damage and the result is clean, but the rule and the practical need pull in different directions.
- Next: merge task 013, write the spec for task 014 from the reference tried in scratch.

## 2026-11-28T03:59Z  S-20261128-0323
- Did: merged task 013 into the job branch (8ec1a69). Wrote the spec for task 014 from the reference tried in scratch: the complete test file (16 tests in all, the first five unchanged), and the three routes specified step by step. Ran the final test file against the reference implementation once more in the scratch copy: 61 passed.
- Learned: added one line to the spec's constraints: repair a damaged file with the file tool, do not use git to restore it.
- Next: dispatch task 014-upload-parts attempt 1.

## 2026-11-28T04:04Z  S-20261128-0323
- Did: dispatched task 014 attempt 1 (coder-default, session ses_coddy014uploadparts, 199 seconds, exit 0). Report: DONE. Reviewed the whole diff: only `videos.py`, the test file and the report changed; the test file is identical to the spec; in `videos.py` only import lines changed above the new code, and the helpers and `create_video` are untouched. The three routes follow the spec step by step: `Content-Length` checked before the body is read, store and database work in `run_in_threadpool`, the job queued in the same commit as the status change, `NoSuchUpload` ignored on cancel. No byte-order marks. Reran the three acceptance commands: build exit 0, 61 passed, `videos` and `jobs` empty afterwards. Accepted task 014.
- Learned: the coder reported that its file tool "did not emit" in this run and wrote the files through the shell instead, checking bytes afterwards. The result is clean. Worth watching: if the file tool keeps failing, runs will get slower.
- Next: merge task 014, try the library API in the scratch copy, write the spec for task 015.

## 2026-11-28T04:05Z  S-20261128-0323
- Did: merged task 014 into the job branch (c976b4e). Tried reference list and read routes with 11 tests in the scratch copy: 72 backend tests pass. Wrote the spec for task 015: the test file given complete, the two routes specified with their signatures.
- Learned: timestamps come out of the API as `2026-07-01T12:01:00Z`. Because the coder's file tool failed in the last run, the spec now allows writing through the shell as a fallback, with a byte check afterwards, and still forbids using git on files.
- Next: dispatch task 015-library-api attempt 1.

## 2026-11-28T04:09Z  S-20261128-0323
- Did: dispatched task 015 attempt 1 (coder-default, session ses_coddy015libraryapi, 131 seconds, exit 0). Report: DONE. Reviewed the whole diff: only the three files the spec named; the test file is identical to the spec; `schemas.py` gained only `VideoList`; `videos.py` gained two imports and the two routes, with the count done in the database and the paging in the query. No byte-order marks. Reran the three acceptance commands: build exit 0, 72 passed, `videos` empty afterwards. Accepted task 015.
- Learned: the coder again had no working file tool and wrote through the shell with byte checks, as the spec now allows. Clean result.
- Next: merge task 015, try thumbnail and preview generation in the scratch copy, write the spec for task 016.

## 2026-11-28T04:11Z  S-20261128-0323
- Did: merged task 015 into the job branch (c027229). Tried reference `make_thumbnail` and `make_preview` with 11 tests in the scratch copy: 83 backend tests pass. Wrote the spec for task 016: the test file given complete, the exact ffmpeg argument lists given as tried, the functions for the coder to write around them.
- Learned: the backend test run now takes about 77 seconds, up from 22, because these tests encode HEVC and tone-map HDR. Decided that an ffmpeg failure raises a new `TranscodeError` (may be temporary, so the job retries) and not `MediaError` (the file is not a usable video, so the job fails at once). An HDR preview reports colour transfer `bt709` after tone mapping.
- Next: dispatch task 016-media-transform attempt 1.

## 2026-11-28T04:16Z  S-20261128-0323
- Did: dispatched task 016 attempt 1 (coder-default, session ses_coddy016mediatransform, 146 seconds, exit 0). Report: DONE. Reviewed the whole diff: only the three files the spec named; the test file is identical to the spec; in `media.py` nothing existing changed, and the constants and both ffmpeg argument lists match the spec exactly. Supervisor fix during review (S2, two characters): `clips.py` had one blank line before the new function and no newline at the end of the file; made it two blank lines and a final newline. Reran the two acceptance commands before the fix: build exit 0, 83 passed in 79 seconds. Accepted task 016.
- Learned: the coder added one-line docstrings to the new functions; harmless.
- Next: merge task 016, try the processing job and worker loop in the scratch copy, write the spec for task 017.

## 2026-11-28T04:19Z  S-20261128-0323
- Did: merged task 016 into the job branch (0d5db77). Tried a reference processing job and worker loop with 8 tests in the scratch copy: 91 backend tests pass, among them the job's "Done when" test (a generated clip uploaded through the API, processed by the worker, found in the library API with duration 3.0, thumbnail and preview) and the same for the phone-style clip (HEVC, rotated, variable frame rate), which comes out upright as 360 by 640. Wrote the spec for task 017: the test file given complete, `processing.py` and `worker.py` specified step by step.
- Learned: the worker stays generic by looking the job kind up in two dictionaries in `processing.py`, one for the handler and one for what to do when a job finally fails. A `MediaError` fails the video at once with its plain message; any other error is retried and the video fails only when attempts run out. The loop takes a `threading.Event`, which makes it testable without signals.
- Next: dispatch task 017-process-video attempt 1.

## 2026-11-28T04:25Z  S-20261128-0323
- Did: dispatched task 017 attempt 1 (coder-default, session ses_coddy017processvideo, 182 seconds, exit 0). Report: DONE. Reviewed: only `processing.py`, `worker.py`, the test file and the report are new; nothing existing changed; the test file is identical to the spec. `processing.py` reads the original through a presigned URL, writes only the thumbnail and preview to a temporary folder, and catches nothing. `worker.py` handles `MediaError` before the general case, rolls back before recording a failure, calls the failure handler only when the job will not be retried, reads the handler dictionaries per job, and never logs a payload. Reran the three acceptance commands: build exit 0, 91 passed in 90 seconds, `['process_video']`. This includes the job's "Done when" test and the phone-footage test. Accepted task 017.
- Learned: the coder left out the two log lines at worker start and stop that the reference had; the spec did not ask for them. Not needed.
- Next: merge task 017, try media delivery with range requests in the scratch copy, write the spec for task 018.

## 2026-11-28T04:28Z  S-20261128-0323
- Did: merged task 017 into the job branch (002c62c). Tried reference thumbnail and preview routes with one-range support and 20 tests in the scratch copy: 111 backend tests pass, the last of them playing an uploaded clip back through the API (preview fetched whole and by range, checked with ffprobe). Wrote the spec for task 018: the test file given complete, the range rules written out as ordered steps with a table of cases.
- Learned: a `StreamingResponse` over a plain generator works with the test client and keeps memory at one chunk; the store's body is closed in a `finally`. Malformed and multi-range headers are answered with the whole file, as HTTP allows.
- Next: dispatch task 018-media-delivery attempt 1.

## 2026-11-28T04:33Z  S-20261128-0323
- Did: dispatched task 018 attempt 1 (coder-default, session ses_coddy018mediadelivery, 161 seconds, exit 0). Report: DONE. Reviewed: only `delivery.py`, the test file, two lines in `main.py` and the report changed; the test file is identical to the spec. `delivery.py` follows the range rules in the order given, streams through a generator that closes the store's body, and reads no object whole. Reran the two acceptance commands: build exit 0, 111 passed in 104 seconds. Accepted task 018. With this, every part of the job's "Done when" is covered by a backend test.
- Learned: found a defect in the test setup that predates this task and is the supervisor's own (task 013 spec): the tests run against the same database (`moments`) and bucket (`moments`) as the running application, and the `clean_library` fixture deletes all videos, all jobs and every object in the bucket. The library has been empty so far, so nothing was lost, but once a person uploads videos a test run would delete their library, originals included, which the project directive forbids. A running worker would also take jobs that tests have queued. This must be fixed before the worker service exists.
- Next: merge task 018. Insert a task before the worker service: tests get their own database `moments_test` and bucket `moments-test`, with a guard in the cleanup fixture. Try it in the scratch copy, then write the spec as task 019. The worker service becomes task 020 and the later tasks move up by one.

## 2026-11-28T04:35Z  S-20261128-0323
- Did: merged task 018 into the job branch (82a80b9). Tried the isolated test setup in the scratch copy: `conftest.py` sets `POSTGRES_DB=moments_test` and `S3_BUCKET=moments-test` before any import, creates the database when missing, and the cleanup refuses to run against anything else; 114 backend tests pass, and afterwards the application's own database in that stack is untouched. Wrote the spec for task 019 with both files given complete. Renumbered the tasks not yet specified: the job now has 14 tasks (019 test isolation, 020 worker service, 021 and 022 frontend, 023 README).
- Learned: setting the two environment variables at the very top of `conftest.py` is enough, because nothing reads the settings at import time. The project's database user may create databases.
- Next: dispatch task 019-test-isolation attempt 1.

## 2026-11-28T04:41Z  S-20261128-0323
- Did: dispatched task 019 attempt 1 (coder-default, session ses_coddy019testisolation, 173 seconds, exit 0). Report: DONE. Reviewed: only `conftest.py`, `test_isolation.py` and the report changed, and both files are identical to the spec. Reran the four acceptance commands: build exit 0, 114 passed in 93 seconds, the database `moments_test` exists and its `videos` table is empty. Extra check: put a marker row in the application database and a marker object in the application bucket before the test run; both were still there afterwards; removed them. Recorded decision 19. Accepted task 019.
- Learned: ten tasks accepted in this session, all on the first attempt with the default coder: 010 to 019. Coder time 1504 seconds in total (137, 140, 68, 167, 199, 131, 146, 182, 161, 173).
- Next: merge task 019. This session has reached the machine limit of ten tasks: write the next-step note, set the status, and end the session with reason `task-limit`. The next session starts at task 020 (worker service).

## 2026-11-28T04:42Z  S-20261128-0323
- Did: merged task 019 into the job branch (405884a). Removed the scratch reference stack (project `momentsref`: containers, volumes, images). Wrote the next-step note for the following session. Ended the session with reason `task-limit`: ten tasks accepted, the limit in `machine.json`.
- Learned: state of the machine at the end of the session: the Moments stack that the owner asked for is still running (db, storage, backend, frontend); its backend and frontend containers were created before job 2 and still run the job 1 images, while the database is already at migration 0002 because earlier test runs of this session applied it there. `docker compose up -d --wait` recreates them from the current images. The application database and bucket are empty.
- Next: a new supervisor session continues at task 020 (worker service).

### Framework feedback
- The session limit of ten tasks was reached in the middle of a job with a human present. The rule is clear and was followed; what a human should do next is less clear from the status file alone. This session writes "start a new supervisor session" under `Next` and sets `State: IDLE`, although `IDLE` is described as "nothing in progress" and a job is in progress.
- The supervisor's own spec (task 013) introduced a cleanup fixture that deleted the application's data. No rule or review step asks "what does this test delete, and where?". A line in the review skill or the task-spec checklist about tests that write or delete shared state would have caught it earlier.
- The coder's file tool failed in three runs of this session ("did not emit"), and it fell back to the shell. The specs now allow that with a byte check. The adapter note for OpenCode could mention it.
- `STATUS.md` and `NEXT.md` are rewritten in full at every checkpoint. With no dispatcher and a checkpoint before every dispatch and after every review, that is about forty full rewrites per ten tasks; this session scripted the mechanical part in scratch. A shipped helper for "accept" and "checkpoint and dispatch" would save supervisor effort and keep the format uniform.

## 2026-11-28T04:51Z  S-20261128-0447
- Did: session start. The framework moved from 0.3.1 (b209b36) to 0.4 (96b08e2) between sessions: reread every rule file, ran `setup\init-project.ps1` (skills refreshed, new skill `coddy-coach-coder`, starter `agent/CODER-GUIDE.md` and `agent/COACHING.md` created). No `STOP`, last session ended cleanly (`IDLE`), tree clean, no lock, both directives unchanged. Filled in the coder guide (standing instructions that every spec used to repeat, the documentation style, patterns with files to imitate) and the coaching notes (briefing method, four diagnoses from the journals, the scorecard row for J001), and started `state/lessons/coder-default.md` on the machine. Measured the existing code against the new ground rule G19: of the backend modules only `delivery.py`, `processing.py`, `worker.py` and half of `media.py` have doc comments; `videos.py` (191 lines), `jobqueue.py`, `models.py`, `schemas.py`, `config.py`, `db.py`, `storage.py`, `health.py` and `main.py` have none, and no frontend file has any. Added tasks 024 to 026 to the plan to document them without changing behaviour; the README task 023 now runs last. The job has 17 tasks, inside the project's limit of 20.
- Learned: the coder's rule file now tells it to read `agent/CODER-GUIDE.md` on every task and to document what it writes (C12), so specs from 020 on leave the standing instructions out.
- Next: try the worker service in a scratch copy under another Compose project name and other ports, then write the spec for task 020.

## 2026-11-28T04:52Z  S-20261128-0447
- Did: tried the worker service in a scratch copy of the repository, under the Compose project `momentsref` with the two published ports moved to 18000 and 18080 by an override file, so the owner's running stack was not touched: `docker compose up -d --wait` exit 0 with five services; a generated 3 second clip sent through the frontend port (create, one part, complete) was `ready` three seconds later with duration 3.0, 640x360, a JPEG thumbnail and a preview that answers a byte range with 206; the worker log shows the job started and succeeded; `docker compose stop worker` ends it in 2 seconds with exit code 0. Wrote the spec for task 020 with the service block given complete, comment lines included.
- Learned: both services say `build: ./backend`, so Compose makes two image names from one build (`moments-backend`, `moments-worker`) that share every layer. After a code change both must be rebuilt (`docker compose build backend worker`); the README task has to say so. Pointing the worker at the backend's image name instead would tie the file to the project name `moments` and break a second copy under another project name.
- Next: dispatch task 020-worker-service attempt 1.

## 2026-11-28T04:54Z  S-20261128-0447
- Did: dispatched task 020 attempt 1 (coder-default, session ses_coddy020workerservice). The run ended after 34 seconds with exit code 1 and this error from the model provider: `ExceededBudget: Key over 24h budget` (the message gives the spend as just over the limit of 1.00 US dollar). The coder had read the spec, its rules, the coder guide and `compose.yaml`, and had changed nothing: the working tree differs from the checkpoint only by the new line in `agent/runs.jsonl`, and there is no report. This is a cause outside the task (environment), so it is not counted as a failed attempt. Did not retry: a spending limit on the coder's key is a control someone set, and spending is the owner's decision (G11, S12). Removed the scratch stack `momentsref` so nothing of this session is left running.
- Learned: the coder's key has a spending limit of 1 dollar per 24 hours; the 19 earlier runs and this one used it up, which puts one coder run at about 5 cents. Two things seen in the coder's log before the error, for the coaching notes: it tried to run `python` on the host with a shell heredoc (the guide forbids host Python; the command failed to parse and did nothing), and when its editing tool did not go through it fell into a row of `echo` commands instead of writing a BLOCKED report.
- Next: blocked on the owner: raise or reset the coder key's budget, or say how to proceed. Then dispatch task 020 again as attempt 2 in a fresh coder session with a short review note.

## 2026-11-28T05:07Z  S-20261128-0447
- Did: asked the owner how to proceed. The owner first chose "Supervisor does the tasks" in the question dialog, then interrupted and wrote: "I've raise the limit, try the coder again". The later instruction counts: the coder does the tasks, as the framework intends.
- Learned: the block lasted a few minutes. The budget on the coder's key is the owner's to change; the supervisor cannot see it or its remaining amount.
- Next: dispatch task 020 attempt 2 in the fresh coder session ses_coddy020workerservicea2.

## 2026-11-28T05:11Z  S-20261128-0447
- Did: dispatched task 020 attempt 2 (coder-default, fresh session ses_coddy020workerservicea2, 153 seconds, exit 0). Report: BLOCKED, nothing changed: the coder could not call its file editing tool, and the supervisor's review note had told it not to use the shell, so it stopped as told. Diagnosed with the skill `coddy-coach-coder`: exported the coder's session and read it. The model reasons "I must now make the edit call" and then emits a shell call with an `echo`, about forty times in a row; the run cost 9 cents, twice a normal one. Cause: a limit of the model in calling that tool (capability), turned into a BLOCKED report by the supervisor's own note (spec gap). Not counted as a retry (S11). Changed: guide item "Always" 3 now says to stop after two tries and gives a shell pattern for writing files that keeps LF and adds no byte-order mark (tried both forms in scratch on a copy of `compose.yaml`); a new review note in the spec withdraws the old one and names the exact lines to replace; coaching notes and the machine's lessons file updated.
- Learned: in earlier sessions the same model fell back to the shell on its own when its editing tool failed, and the runs passed. Taking that fallback away was the mistake. The session export (`opencode session export`) is the tool for diagnosing a coder run.
- Next: dispatch task 020 attempt 3 in a fresh coder session, ses_coddy020workerservicea3.

## 2026-11-28T05:17Z  S-20261128-0447
- Did: dispatched task 020 attempt 3 (coder-default, fresh session ses_coddy020workerservicea3, 158 seconds, exit 0). Report: DONE; the editing tool worked at the first try this time. Reviewed: only `compose.yaml` and the report changed; the added block is the spec's, character for character, with one empty line before and after; no byte-order mark, no carriage return. Reran the six acceptance commands: config exit 0, build worker exit 0, `up -d --wait` exit 0, five services running, build backend exit 0, 114 passed in 88 seconds. The owner's stack now runs the job 2 images with the worker; through the frontend port the health check answers ok and the library is empty. Did not upload a test clip into the owner's library (an original is never deleted); the same service block processed a real upload in the scratch copy before the spec was written, and the job's final check does it again in a fresh clone. Accepted task 020. Also fixed the supervisor's own slip from the last checkpoint: the guide's new item 3 pointed at a section "Writing a file through the shell" that a scripting mistake had left out of the file; the section is in now.
- Learned: three runs for one small task, none of them a retry in the framework's sense: one stopped by the spending limit, one BLOCKED by the model's tool-calling loop plus the supervisor's note, one clean. Coder time 34, 153 and 158 seconds. The supervisor's helper scripts must not put text that contains `'@` into a PowerShell here-string: write such files with the file tool.
- Next: merge 020. Then task 021, the frontend API client: try a reference version in the scratch copy first.

## 2026-11-28T05:20Z  S-20261128-0447
- Did: merged task 020 into the job branch (6dc2cce). Read the frontend code. Wrote a reference `videos.ts` (types, `listVideos`, `uploadVideo` with `File.slice`, retries and cancel, two formatting helpers) and a test file with a scripted fake fetch in the scratch copy: 37 frontend tests pass (12 old, 25 new) and the type check is clean. Recorded decision 20 (page of 200, which errors are retried, cancel on failure). Wrote the spec for task 021: the test file given complete, the module described by its exports, signatures and ordered steps, with a table for the part retries.
- Learned: in the jsdom test environment a `File` built from a `Uint8Array` can be sliced and the pieces are `Blob` objects with the right sizes, so the upload logic is testable without a browser. A fake fetch that only records method, URL and body size is enough.
- Next: dispatch task 021-frontend-api attempt 1.

## 2026-11-28T05:22Z  S-20261128-0447
- Did: dispatched task 021 attempt 1 (coder-default, session ses_coddy021frontendapi, 98 seconds, exit 0). Report: DONE. Reviewed: only `frontend/src/videos.ts`, `frontend/src/videos.test.ts` and the report are new; the test file is identical to the spec. Read `videos.ts` against the spec: the ten exports and no more, the steps of `uploadVideo` in the given order, the retry table implemented as written (5xx and network failure tried again, 4xx thrown at once), cancel on failure with the original error rethrown, the file touched only through `slice`, `name`, `size` and `type`. Read as the next person would: a header comment, a doc comment on every export and both helpers, comments that say why at the three places where the code branches. Reran the four acceptance commands: build exit 0, 37 passed, type check exit 0, the grep finds nothing. Accepted task 021.
- Learned: with the standing instructions in the guide the spec was about a third shorter than its predecessors' boilerplate would have made it, and the coder documented the module without the spec spelling out each comment. Its editing tool worked throughout this run; it wrote its report through the shell first and then redid it with the file tool, because the guide says to prefer it.
- Next: merge 021. Then task 022, the library page: reference version in the scratch copy first.
