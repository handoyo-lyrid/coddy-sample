# Moments

Moments is a self-hosted web app that takes raw holiday videos, suggests the moments worth sharing, and lets a person review, trim and export them as short clips.

It runs entirely on your own machine. It is for a single user, has no accounts, and listens on localhost only. Nothing is sent anywhere: there is no telemetry and no cloud service.

Current state: the library, manual clips and suggested moments work. A person uploads videos from the browser and plays them. The app analyses each video and suggests moments worth sharing, each with a reason; a person accepts, adjusts or dismisses each one. Any part of a video can also be marked by hand. Accepted and marked moments are exported as short MP4 files that can be downloaded. What was said in the videos can be searched. Ranking the moments with a vision model and joining clips into a reel come in later work.

## Requirements

- Docker with Docker Compose v2. Developed with Docker 29.9 and Compose 5.7.
- Nothing else needs to be installed. Python, Node, Postgres and the object store all run in containers.
- Ports 8000 and 8080 must be free on 127.0.0.1.
- The images need about 3 GB of disk space, and the image for the frontend tests another 0.5 GB. The backend image alone is about 1.8 GB, because it contains ffmpeg, the speech recogniser and its model.
- The first build downloads the speech model (about 145 MB, see "Suggested moments" below). After that, nothing is downloaded while the app runs.
- The optional page check (see Tests) needs another 3.7 GB for its browser image.

## Run it

Start everything:

```
docker compose up -d --wait
```

The first start builds the images and can take a few minutes. The command returns when all five services are up.

After changing code, or after fetching a newer version, rebuild and restart in one step:

```
docker compose up -d --build --wait
```

Open `http://127.0.0.1:8080/` in a browser. The page has two views, chosen with the buttons at the top: Library, which is shown first, and System status. The status view shows three rows, Backend, Database and Object storage, each marked OK, Error or Unknown, and refreshes every 10 seconds.

Stop everything:

```
docker compose down
```

Data is kept in two Docker volumes, `moments_db-data` and `moments_storage-data`, and survives `docker compose down`. The command `docker compose down -v` also deletes these volumes and with them all data.

## Using the library

1. Press "Add videos" and choose one or more video files. They are uploaded one after the other, and each shows its progress in percent.
2. A file is sent in parts of 16 MiB. Files of several gigabytes work, and neither the browser nor the backend ever holds a whole file in memory.
3. Keep the page open until an upload is finished. Closing or reloading the page stops it.
4. After the upload the video shows "Processing..." while the worker reads its length, picture size and recording time and makes a thumbnail and a preview. The list updates by itself.
5. A video that is ready has a Play button. The player shows the preview, not the original. Play opens a panel with the player, the clip editor and the clips of that video.

The preview is an MP4 with H.264 video and AAC stereo sound, at most 1280 pixels on its longer side and at most 30 frames per second. HDR video is converted to standard colours, and video that a phone recorded sideways is shown upright.

If a file is not a video, or cannot be read, its row shows "Failed:" and the reason.

The original file is stored unchanged. The app never modifies or deletes an original.

Known limits:

- The list shows the newest 200 videos.
- An upload that was interrupted leaves a row that says "Upload not finished", and there is no button to remove it yet.
- A video cannot be deleted yet.

## Suggested moments

After a video has been processed, the worker analyses it and suggests up to 12 moments. The panel of a video (press Play) shows them under the player, under "Suggested moments", best first.

What the analysis looks at, all on this machine:

- Loud parts: half a second at a time, how much louder the sound is than the video's own usual level.
- Cheering, applause or laughter: sound that is both loud and noise-like. There is no model for this; it is recognised by the shape of the sound, so wind or traffic can look like cheering too.
- Speech: what is said, transcribed by a speech recogniser (faster-whisper with the multilingual "base" model) that runs on the CPU. It detects the language by itself.
- Scene changes: where the picture cuts to a new scene.

Signals that are close together become one moment, from a second before the first to a second after the last, between 3 and 30 seconds long. The score, from 0 to 100, is higher when several kinds of signal come together. The reason says in plain words what was found, for example `Loud: 26 dB louder than the rest of the video. Sounds like cheering, applause or laughter.` or `Someone says: "Happy birthday to you."`.

What a person can do with each moment:

- Play: the player jumps to the moment's start. The bar above the list shows every moment over the video's length; pressing a mark does the same.
- Dismiss: the moment leaves the bar and is shown faded, with Restore to undo it.
- Adjust: change the start and end fields and press "Save times". What the analysis proposed is kept as well.
- Accept and export: give the clip a name and press the button. This makes a clip exactly as the editor below does (see "Making clips"); it appears under "Clips of this video". Nothing is exported until a moment is accepted.

Every decision is saved at once and is still there after a restart.

Videos uploaded before this version, and videos whose analysis failed, show a "Find moments" or "Try again" button instead.

How long it takes: the analysis reads the video's preview, not the original. On a machine with 8 CPU cores it takes roughly a quarter of the video's length, most of it for the speech. The worker does one job at a time, so an export asked for meanwhile waits until the analysis is done.

Search: the field "Search what was said" above the library searches every transcript. Words must all appear, "quoted words" in that order, `or` allows either and a leading `-` leaves a word out. A match shows the video, the time and the words; pressing it opens the video at that time.

The speech model is part of the backend image. It is downloaded once, when the image is built, from Hugging Face (`Systran/faster-whisper-base` at a fixed revision); the app runs with downloads switched off. No sound, transcript or search leaves the machine.

## Making clips

Steps:

1. Press Play on a video. Under the player is the clip editor, "New clip".
2. Move the player to where the clip should begin and press "Set start". Move it to where the clip should end and press "Set end". The two number fields show the marks in seconds and let you correct them by tenths of a second. The bar above them shows which part of the video is marked.
3. Type a name for the moment and press "Export clip". A clip needs a name and must be at least half a second long; the editor says so and keeps the button disabled until both are true.
4. The clip appears under "Clips of this video" with "Exporting..." next to it. The worker makes the file in the background and the list updates by itself. When the clip is ready it has a Download link.

What an exported clip is:

- An MP4 with H.264 video and AAC stereo sound, at most 1920 pixels on its longer side and at most 60 frames per second, with the index at the front of the file. This is what phones and messaging apps play without converting.
- It is cut from the original, not from the preview, and encoded anew. That makes the cut exact to the frame.
- HDR video is converted to standard colours, and video that a phone recorded sideways comes out upright.
- It carries no metadata of the original. A phone's file can contain the place where it was recorded; a clip is made to be passed on.
- The original is only read. Every clip is a new file in the object storage.
- If an export fails, the clip's row shows "Failed:" and the reason.

Known limits:

- A clip cannot be renamed, changed or deleted yet (make another one instead).
- The list shows the newest 200 clips of a video.

## Services

| Service | Image | What it does |
|---|---|---|
| `db` | `postgres:18` | The database. Not reachable from outside Docker. |
| `storage` | `rustfs/rustfs:1.0.7` | S3-compatible object storage for video files. Not reachable from outside Docker. |
| `backend` | built from `backend/` (Python 3.13, FastAPI) | The API, on `http://127.0.0.1:8000`. Applies database migrations and creates its storage bucket when it starts. |
| `worker` | the same image as `backend` | Runs the background jobs, one at a time: for each uploaded video it reads the facts about the file and makes the thumbnail and the preview with ffmpeg, then analyses it for suggested moments; it also exports clips. Not reachable from outside Docker. |
| `frontend` | built from `frontend/` (React, served by nginx) | The web page, on `http://127.0.0.1:8080`. Passes requests under `/api/` on to the backend. |

To see what the worker is doing, read its log. It writes one line when a job starts and one when it finishes, with the outcome.

```
docker compose logs worker
```

## Health check

`GET /api/health` reports whether the backend can reach the database and the object storage. It is available at `http://127.0.0.1:8000/api/health` and, through the frontend, at `http://127.0.0.1:8080/api/health`.

When everything is reachable it answers with HTTP 200 and:

```json
{"status":"ok","checks":{"database":{"status":"ok"},"storage":{"status":"ok"}}}
```

When something is not reachable it answers with HTTP 503, `"status":"degraded"`, and the failing check carries an error name, for example:

```json
{"status":"degraded","checks":{"database":{"status":"ok"},"storage":{"status":"error","detail":"EndpointConnectionError"}}}
```

## API

The frontend uses these routes; they are also reachable directly on `http://127.0.0.1:8000`.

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
| `POST /api/clips` | Creates a clip and queues its export. The body is JSON with `video_id`, `name`, `start_seconds` and `end_seconds`. Answers 201 with the clip. Answers 409 if the video is not ready, and 422 with a sentence that says why if the name is empty, the start is past the end of the video, or the clip would be shorter than half a second. An end past the end of the video is moved to the end. |
| `GET /api/clips` | The clips, newest first, as `{"items": [...], "total": N}`. Query parameters: `video_id` (only the clips of that video), `limit` (1 to 200, default 50) and `offset`. |
| `GET /api/clips/{id}` | One clip. |
| `GET /api/clips/{id}/file` | The exported MP4 of a ready clip. It supports `Range` requests. With `download=true` it is sent as an attachment named after the clip. |
| `GET /api/videos/{id}/moments` | The state of the video's analysis and its suggested moments, best first, as `{"analysis_status": ..., "analysis_error": ..., "items": [...]}`. Dismissed moments are included. |
| `POST /api/videos/{id}/analysis` | Queues the analysis of a ready video that was never analysed or whose analysis failed. Answers 202. Answers 409 if the video is not ready, its analysis is already queued, or it is already analysed. |
| `PATCH /api/moments/{id}` | Saves a decision about a moment. The body is JSON with any of `start_seconds`, `end_seconds` and `status` (`suggested` or `dismissed`). The range follows the rules of a new clip. Answers 409 if the moment is already accepted. |
| `POST /api/moments/{id}/accept` | Accepts a moment: makes its clip and queues the export. The body is JSON with `name` and, optionally, `start_seconds` and `end_seconds`. Answers 201 with `{"moment": ..., "clip": ...}`, and with the same errors as `POST /api/clips`. Answers 409 if the moment is already accepted. |
| `GET /api/search` | Searches what was said. Query parameters: `q` (1 to 200 characters) and `limit` (1 to 100, default 20). Answers `{"items": [...], "total": N}`, each item with `video_id`, `filename`, `start_seconds`, `end_seconds` and `text`, best match first. |

A video's `status` is `uploading`, `processing`, `ready` or `failed`. A failed video carries the reason in `error`.

A clip's `status` is `processing`, `ready` or `failed`. A failed clip carries the reason in `error`.

A video's `analysis_status` is null (never analysed), `queued`, `done` or `failed`; a failed analysis carries the reason in `analysis_error`. A moment's `status` is `suggested`, `accepted` or `dismissed`; an accepted moment carries its clip's id in `clip_id`.

## Configuration

All configuration is environment variables. Docker Compose loads `.env.example` first and then `.env` if it exists, so the app runs without any setup.

To change a value, copy `.env.example` to `.env` and edit the copy. `.env` is ignored by git; never commit it.

The values in `.env.example` are defaults for local use only.

| Variable | Default | Meaning |
|---|---|---|
| `POSTGRES_USER` | set in `.env.example` | Database user |
| `POSTGRES_PASSWORD` | set in `.env.example` | Database password |
| `POSTGRES_DB` | set in `.env.example` | Database name |
| `RUSTFS_ACCESS_KEY` | set in `.env.example` | Object storage access key |
| `RUSTFS_SECRET_KEY` | set in `.env.example` | Object storage secret key |
| `POSTGRES_HOST` | `db` | Database host as seen by the backend |
| `POSTGRES_PORT` | `5432` | Database port |
| `S3_ENDPOINT_URL` | `http://storage:9000` | Object storage endpoint as seen by the backend |
| `S3_BUCKET` | `moments` | Bucket the app stores its files in |
| `S3_REGION` | `us-east-1` | Region name sent to the object storage |
| `UPLOAD_PART_SIZE_BYTES` | `16777216` | Size of one part of an upload in bytes (16 MiB) |
| `TRANSCRIBE_THREADS` | `4` | CPU threads the speech recogniser may use |
| `TRANSCRIBE_MODEL_DIR` | `/opt/whisper/base` | Folder of the speech model inside the image. If no model is there, moments are suggested without speech. |

Postgres reads its user, password and database name only when its volume is first created. Changing them later does not change an existing database.

## Tests

Backend tests (332 tests, about five minutes on an idle machine, and longer while the app is processing videos; the speech tests load the model and transcribe). They run against the real database and object storage, but in a database (`moments_test`) and a bucket (`moments-test`) of their own. They never touch the videos in the app, so it is safe to run them while the app is in use. They make their own small test videos with ffmpeg; the repository contains no media files.

```
docker compose run --rm backend pytest -q
```

Frontend tests (139 tests) and the type check:

```
docker compose run --rm frontend-test
docker compose run --rm frontend-test npm run typecheck
```

One of the backend tests fails when a module, class or function of the backend has no docstring.

The tests run from the built images, not from the folders on disk. After changing code, rebuild before testing:

```
docker compose build backend worker frontend frontend-test
```

### Page check

A real browser without a window walks through the app: it uploads a video, plays it, marks and exports a clip, downloads it, and looks at the status view, in Chromium and in WebKit (the engine of Safari). Then, in Chromium, it uploads a generated video with speech, a loud part and crowd-like noise, waits for the suggested moments, plays, dismisses and accepts them, and searches for a spoken word. It saves a screenshot after every step to the folder `e2e/out`. It runs against a copy of the app that has its own database and object storage and publishes no ports, so it never touches your videos and can run while the app is in use. Run it:

```
docker compose -p moments-e2e -f compose.yaml -f compose.e2e.yaml run --build --rm page-check
```

It prints `PAGE CHECK PASSED` at the end and takes two to five minutes. Then throw the copy away:

```
docker compose -p moments-e2e -f compose.yaml -f compose.e2e.yaml down -v
```

Always type `-p moments-e2e` in both commands. Without it the second command would stop the real app and delete its data.

## Dependencies

Backend: direct dependencies are listed in `backend/requirements.in`. The complete pinned set is `backend/requirements.txt`, which is generated, not edited by hand. After changing `requirements.in`:

```
docker compose run --rm backend-lock
```

Frontend: dependencies are listed with exact versions in `frontend/package.json`. After changing it, regenerate `frontend/package-lock.json`:

```
docker compose run --rm frontend-lock
```

Page check: its one dependency, the `playwright` package, is listed with an exact version in `e2e/package.json`. The version must be the same as the version in the image name in `e2e/Dockerfile`. After changing it, regenerate `e2e/package-lock.json`:

```
docker compose run --rm e2e-lock
```

Rebuild the images afterwards.

## Database migrations

Migrations are Alembic files in `backend/migrations/versions/`. The backend applies them every time it starts, and the tests apply them before they run.

To add one, create a new file in that folder that follows `0001_create_jobs.py`: give it a new `revision`, set `down_revision` to the previous revision, and write `upgrade()` and `downgrade()`. Then rebuild the backend image.

## Layout

```
compose.yaml          all services
.env.example          default configuration
compose.e2e.yaml      the page check's copy of the app
backend/
  app/                the API and the worker (FastAPI, ffmpeg)
  migrations/         database migrations (Alembic)
  tests/              backend tests (pytest)
  requirements.in     direct dependencies
  requirements.txt    generated lock file
frontend/
  src/                the web page (React, TypeScript)
  nginx.conf          serves the page and proxies /api/
  package.json        dependencies
  package-lock.json   generated lock file
e2e/                  the page check (Playwright)
.coddy-agent/         records of the agents that build this project
```
