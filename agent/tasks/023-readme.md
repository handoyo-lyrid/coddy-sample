# 023: README for the library

## Goal
`README.md` describes the system as it is now: a person can upload videos, the worker makes a thumbnail and a preview for each, and the library page lists and plays them. Today the README still describes the state before that work. Every fact needed is given below and has been checked; the task is to write it up clearly.

## Context
- You change one file, `README.md` at the repository root. You change no code and run no containers except for the acceptance commands, which only read the file.
- Write for a person who is new to the project and comfortable with a terminal. Plain, direct sentences. No marketing language, no emoji, no badges.
- Use only the facts in this spec and what the README already says. Do not add commands, options, URLs, version numbers or features that are not written here. If something seems to be missing, say so in your report; do not fill the gap.
- Sections that this spec does not mention stay exactly as they are: `## Requirements` (except for the one line added below), `## Health check`, `## Dependencies` and `## Database migrations`.

## Files

### Change `README.md`
The sections keep their order. Two sections are new: `## Using the library` goes directly after `## Run it`, and `## API` goes directly after `## Health check`. Commands go in fenced code blocks, one command per line, exactly as written here.

#### `# Moments` (the introduction)
Keep the first two paragraphs. Replace the third paragraph, which starts with "Current state:", with this fact:

- Current state: the library works. A person uploads videos from the browser, the app makes a thumbnail and a browser-playable preview for each one, and the library page lists the videos and plays them. Cutting clips and suggested moments come in later work.

#### `## Requirements`
Add one line to the list:

- The images need about 2.3 GB of disk space, and the image for the frontend tests another 0.5 GB. The backend image alone is about 1 GB, because it contains ffmpeg.

#### `## Run it`
Keep the section, with these changes:

- The start command returns when all five services are up (it said "all four services are healthy").
- Replace the paragraph about the status page with: open `http://127.0.0.1:8080/` in a browser. The page has two views, chosen with the buttons at the top: Library, which is shown first, and System status. The status view shows three rows, Backend, Database and Object storage, each marked OK, Error or Unknown, and refreshes every 10 seconds.
- Add after the start command: after changing code, or after fetching a newer version, rebuild and restart in one step:

  ```
  docker compose up -d --build --wait
  ```

#### `## Using the library` (new)
Write these facts as a short numbered list of steps followed by a few paragraphs or a list:

- Press "Add videos" and choose one or more video files. They are uploaded one after the other, and each shows its progress in percent.
- A file is sent in parts of 16 MiB. Files of several gigabytes work, and neither the browser nor the backend ever holds a whole file in memory.
- Keep the page open until an upload is finished. Closing or reloading the page stops it.
- After the upload the video shows "Processing..." while the worker reads its length, picture size and recording time and makes a thumbnail and a preview. The list updates by itself.
- A video that is ready has a Play button. The player shows the preview, not the original.
- The preview is an MP4 with H.264 video and AAC stereo sound, at most 1280 pixels on its longer side and at most 30 frames per second. HDR video is converted to standard colours, and video that a phone recorded sideways is shown upright.
- If a file is not a video, or cannot be read, its row shows "Failed:" and the reason.
- The original file is stored unchanged. The app never modifies or deletes an original.
- Known limits, as a list of their own: the list shows the newest 200 videos; an upload that was interrupted leaves a row that says "Upload not finished", and there is no button to remove it yet; a video cannot be deleted yet.

#### `## Services`
The table gets a fifth row, between `backend` and `frontend`:

| Service | Image | What it does |
|---|---|---|
| `worker` | the same image as `backend` | Runs the background jobs: for each uploaded video it reads the facts about the file and makes the thumbnail and the preview with ffmpeg. Not reachable from outside Docker. |

Add below the table: to see what the worker is doing, read its log. It writes one line when a job starts and one when it finishes, with the outcome.

```
docker compose logs worker
```

#### `## API` (new)
Start with one sentence: the frontend uses these routes; they are also reachable directly on `http://127.0.0.1:8000`. Then this table:

| Method and path | What it does |
|---|---|
| `GET /api/health` | The health check described above. |
| `POST /api/videos` | Starts an upload. The body is JSON with `filename`, `size_bytes` and `content_type`. Answers 201 with the new video, `part_size` and `part_count`. |
| `PUT /api/videos/{id}/parts/{n}` | Sends part `n` of the file as the request body. Parts are numbered from 1, and every part except the last is exactly `part_size` bytes long. Answers 204. |
| `POST /api/videos/{id}/complete` | Finishes the upload. The video's status becomes `processing`. Answers 409 with the numbers of the missing parts if any are missing. |
| `DELETE /api/videos/{id}` | Cancels an unfinished upload. A video whose upload is finished cannot be deleted. |
| `GET /api/videos` | The library, newest first, as `{"items": [...], "total": N}`. Query parameters: `limit` (1 to 200, default 50) and `offset`. |
| `GET /api/videos/{id}` | One video. |
| `GET /api/videos/{id}/thumbnail` | The JPEG thumbnail of a ready video. |
| `GET /api/videos/{id}/preview` | The MP4 preview of a ready video. It supports `Range` requests, so a browser can jump to any position. |

Add below the table: a video's `status` is `uploading`, `processing`, `ready` or `failed`. A failed video carries the reason in `error`.

#### `## Configuration`
Keep the section and add one row at the end of the table:

| Variable | Default | Meaning |
|---|---|---|
| `UPLOAD_PART_SIZE_BYTES` | `16777216` | Size of one part of an upload in bytes (16 MiB) |

#### `## Tests`
Keep the three commands that run tests. Change the text around them to say:

- Backend: 130 tests, which take about a minute and a half. They run against the real database and object storage, but in a database (`moments_test`) and a bucket (`moments-test`) of their own. They never touch the videos in the app, so it is safe to run them while the app is in use. They make their own small test videos with ffmpeg; the repository contains no media files.
- Frontend: 53 tests.
- One of the backend tests fails when a module, class or function of the backend has no docstring.
- The rebuild command before testing is now:

  ```
  docker compose build backend worker frontend frontend-test
  ```

#### `## Layout`
In the tree, change the text of one line and nothing else: the line for `app/` under `backend/` now reads `the API and the worker (FastAPI, ffmpeg)` instead of `the API (FastAPI)`.

## Constraints
- Markdown only. No HTML tags, no images, no table of contents. ASCII characters only.
- Keep the file under 260 lines.
- Do not copy the actual user names, passwords or keys from `.env.example` into the README.
- Do not create or change any file other than `README.md` and your report. In particular do not change `AGENTS.md`, `.env.example`, `compose.yaml` or anything under `agent/` except your report.

## Settings
- runMinutes: 9
- reason: this machine has no dispatcher, so the supervisor starts the coder in the foreground, and its tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root. Each of the first seven prints `README.md:` followed by a count; the count must be at least 1 and the exit code 0.

- `git grep --no-index -c "docker compose logs worker" -- README.md`
- `git grep --no-index -c "docker compose build backend worker frontend frontend-test" -- README.md`
- `git grep --no-index -c "docker compose up -d --build --wait" -- README.md`
- `git grep --no-index -c "moments_test" -- README.md`
- `git grep --no-index -c "UPLOAD_PART_SIZE_BYTES" -- README.md`
- `git grep --no-index -c "/api/videos/{id}/preview" -- README.md`
- `git grep --no-index -c "Add videos" -- README.md`

And these two must find nothing (each prints nothing, exit code 1):

- `git grep --no-index -c "moments-local-only" -- README.md`: proves no default password or key was copied into the README.
- `git grep --no-index -c "all four services" -- README.md`: proves the old text about four services is gone.
