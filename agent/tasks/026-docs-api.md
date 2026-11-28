# 026: Document the upload and library routes and the clip helpers

## Goal
`backend/app/videos.py`, the largest undocumented module, and `backend/tests/clips.py` get their documentation. Both are then taken out of the list of files the documentation test skips. The code itself does not change: after this task everything behaves exactly as before.

## Context
- Whoever continues this project has only what is on the page. A docstring says what the thing is for and, where the code alone does not show it, why it is the way it is. The facts and reasons for each item are given below; put them into the documentation in your own plain words.
- Follow "Documentation style" in the coder guide and imitate `backend/app/jobqueue.py`: a one-line module docstring as the very first line of the file; one summary sentence in the imperative per function, then more sentences only where there is something to add; one `Raises ...` sentence per error; no `Args:` or `Returns:` headings.
- For a route, the docstring says what the request does, what it answers, and each error with its HTTP status.
- `backend/tests/test_documentation.py` fails for every module, class and function without a docstring, except in the files named in its set `NOT_YET_DOCUMENTED`.
- **Only docstrings and comments may be added** to the two source files. Do not change, add, remove, rename or reorder any code, import or blank line between statements. The supervisor compares the code with all documentation removed, before and after; any difference fails the task.
- Six functions in `clips.py` already have a docstring (`make_plain_clip` and the other `make_...` functions). Leave those as they are.

## Files

### Change `backend/app/videos.py`

| Where | What to add |
|---|---|
| Module | Docstring: the upload and library routes of the videos API, under `/api/videos`. A file arrives in parts, and each part goes straight into a multipart upload of the object storage, so the backend never holds more than one part in memory. |
| `MAX_PARTS` | A `#` comment on the line above: the object storage accepts at most 10000 parts per upload. With parts of 16 MiB that allows files of about 156 GiB. |
| `part_count` | Docstring: return how many parts a file of `size_bytes` has when it is cut into pieces of `part_size`. The last part may be shorter. |
| `expected_part_length` | Docstring: return how many bytes the part with this number must have: `part_size` for every part except the last, and what is left for the last. |
| `display_name` | Docstring: return the file name without any folder in front of it and without spaces around it. Some browsers send a whole path. |
| `original_key` | Docstring: return the object key for a video's original: `originals/{id}/original.{extension}`. The extension is kept, in lower case, only when it is one to eight letters or digits; otherwise the key has no extension. That way nothing a person typed into a file name can end up as an odd object key. |
| `get_video_or_404` | Docstring: return the video with this id. Raises `HTTPException` 404 when there is none. |
| `create_video` | Docstring: start an upload. Creates a multipart upload in the object storage and a video row with the status `uploading`, and answers 201 with the video, the part size and the number of parts to send. Raises 422 when the file name is empty once its folder is removed, and 413 when the file would need more than `MAX_PARTS` parts. |
| `store_part` | Docstring: check one part and store it in the object storage. It runs in a worker thread, so it opens a database session of its own instead of sharing one with the request. Raises 404 for an unknown video, 409 when the upload is already finished, and 400 when the part number is out of range or the body does not have exactly the expected length. |
| `put_part` | Docstring: receive one part of an upload and answer 204. This is the only `async` route, because the body has to be awaited. The size is checked from the `Content-Length` header before the body is read, so a part that is too large is refused without being taken into memory; the storing itself blocks and therefore runs in a thread. Raises 411 without a `Content-Length` and 413 when it is larger than the part size, and what `store_part` raises. |
| `stored_parts` | Docstring: ask the object storage which parts of this upload it has, and return them as part number to (size in bytes, ETag). |
| `complete_upload` | Docstring: finish an upload. Checks that every part is stored with the right size, completes the multipart upload, sets the video to `processing` and queues its `process_video` job in the same transaction. Answers with the video. Raises 404 for an unknown video, 409 when the upload is already finished, and 409 with the detail `{"message": "upload is incomplete", "missing_parts": [...]}` when parts are missing or have the wrong size. |
| `cancel_upload` | Docstring: cancel an unfinished upload: abort the multipart upload and delete the video row, then answer 204. It does not matter if the storage no longer knows the upload. Only a video that is still `uploading` can be cancelled, because a finished original is never deleted. Raises 404 for an unknown video and 409 when the upload is already finished. |
| `list_videos` | Docstring: return one page of the library, newest first, and the number of videos in the whole library. `limit` is 1 to 200 (default 50), `offset` is how many videos to skip. |
| `get_video` | Docstring: return one video. Raises 404 when there is none with this id. |

### Change `backend/tests/clips.py`

| Where | What to add |
|---|---|
| Module | Docstring: makes the small video files the tests use, with ffmpeg, from a test pattern and a tone. No media file is kept in the repository. |
| `FFMPEG` | A `#` comment on the line above: the start of every ffmpeg command here: never read from the keyboard, print only errors, overwrite the output file. |
| `CREATION_TIME` | A `#` comment on the line above: the creation time written into the clips that have one; tests compare the recording time they read with it. |
| `_video` | Docstring: return the ffmpeg input arguments for a test pattern video of this picture size, frame rate and length in seconds. |
| `_tone` | Docstring: return the ffmpeg input arguments for a 440 Hz tone of this length in seconds. |
| `_run` | Docstring: run ffmpeg with the common start and these arguments. Raises `subprocess.CalledProcessError` when ffmpeg fails. |

### Change `backend/tests/test_documentation.py`
Remove these two lines from the set `NOT_YET_DOCUMENTED`, and change nothing else in the file:

```python
    "app/videos.py",
    "tests/clips.py",
```

The set then holds two names: `"app/media.py"` and `"tests/conftest.py"`.

## Constraints
- Python 3.13. No new dependencies.
- New lines are at most 110 characters long. Leave existing longer code lines as they are.
- Do not create or change any file other than the three named above and your report.
- Do not copy any value from `.env.example` into a docstring.

## Settings
- runMinutes: 9
- reason: this machine has no dispatcher, so the supervisor starts the coder in the foreground, and its tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order.

- `docker compose build backend`: exit code 0.
- `docker compose run --rm backend pytest -q tests/test_documentation.py`: exit code 0, and the last line of the output contains `14 passed`. (With the two names removed from the set and the files not yet documented, it reports 2 failed.)
- `docker compose run --rm backend pytest -q`: exit code 0, and the last line of the output contains `128 passed`. (Before this task it reports `126 passed`.)
