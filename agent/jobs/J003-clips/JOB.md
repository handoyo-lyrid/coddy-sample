# J003: Manual clips: cut and export

Status: DONE
Opened: 2026-11-28 by S-20261128-0643
Source: project directive work queue item "Manual clips: cut and export"
Project directive updated: 2026-11-28
Main directive updated: 2026-11-28

## Settings
None set on the work queue item. Machine defaults apply: supervisor `supervisor-default` at effort `high`, coder `coder-default`, no escalation profiles, `continuous` on (10 tasks per session, then roll over).

## Goal
On a video's timeline a person marks a start and an end, names the moment, and exports it as an MP4 that plays on phones and in messaging apps. Exported clips are stored in object storage and can be downloaded. Originals are never changed.

## Done when
- An automated test cuts seconds 10 to 20 of a sample clip and the exported file's duration, checked with ffprobe, is within half a second of 10 seconds; the clip has video and audio.
- Project constraint for every job: the README is current and all tests pass from a clean clone (`docker compose run --rm backend pytest -q`, `docker compose run --rm frontend-test`).

## Approach
Backend first, each task testable on its own: the `clips` table, the ffmpeg cut, the API to create and list clips, the export job that the existing worker runs, and the route that serves an exported file. Then the frontend: the API client, the editor under the player (mark start and end, name, export), and the list of a video's clips with download. Then the panel that puts the three together (task 039, split from 036 because of its size), a scripted check of the real page in a headless browser, which the directive now grants, and the README. The supervisor verifies the "Done when" list from a fresh clone before closing the job.

Decisions: `agent/DECISIONS.md` entries 23 to 26. The queue, the worker, the media helpers and the delivery code of job 2 are reused.

## Tasks

| ID | Title | Status |
|---|---|---|
| 029 | clip-model: `Clip` model and the `clips` table | accepted |
| 030 | clip-cut: `make_clip`, an exact cut as a phone-friendly MP4 | accepted |
| 031 | clip-api: create, list and get clips | accepted |
| 032 | clip-export: the export job and its end-to-end test | accepted |
| 033 | clip-file: serve and download an exported clip | accepted |
| 034 | frontend-clips-api: client for the clips API | accepted |
| 035 | frontend-clip-editor: mark start and end, name, export | accepted |
| 036 | frontend-clip-list: a video's clips with state and download | accepted |
| 039 | frontend-video-panel: video, editor and list together, opened from the library | accepted |
| 037 | page-check: a headless browser walks through upload, play and cut | accepted |
| 038 | readme: bring the README up to date | accepted |

## Outcome
Closed on 2026-11-28 by S-20261128-0815. Delivered on branch `job/J003-clips`, 11 tasks (029 to 039), all accepted on the first attempt.

- **Marking a clip:** Play on a video opens a panel with the player, a clip editor and the clips of that video. "Set start" and "Set end" take the player's position; two number fields correct the marks by tenths of a second; a bar shows the marked part; a name and "Export clip" send it. The editor refuses, with a sentence, a clip without a name or shorter than half a second.
- **Exporting:** the API records the clip and queues an `export_clip` job in one transaction. The worker cuts the piece out of the original through a presigned URL, encodes it anew (so the cut is exact to the frame), probes the result, stores it as `clips/{id}.mp4` and marks the clip ready with the real length, picture size and size in bytes. A failing export is retried and then marks the clip failed with the reason.
- **The file:** MP4 with H.264 high profile and AAC stereo, at most 1920 pixels on the longer side and 60 frames per second at a constant rate, index at the front, HDR tone-mapped, rotation applied, no metadata of the original.
- **Downloading:** `GET /api/clips/{id}/file` streams the file with byte ranges; with `download=true` it is an attachment named after the clip, in ASCII and in UTF-8. The clip list shows a Download link for every ready clip.
- **Originals are never changed:** the export only reads them; a test compares an original's bytes before and after an export, and the database refuses to delete a video that has clips.
- **A page check in a real browser** (`e2e/`, decision 27): Chromium and WebKit walk through upload, play, mark, export, download and the status view against a throwaway copy of the app, with screenshots. The directive granted the browser image on 2026-11-28.
- **Tests:** 212 backend tests and 92 frontend tests. The README, the project facts in `AGENTS.md`, the coder guide and the coaching notes are current.

Checked against "Done when", from a fresh clone of the branch with all images built without cache, under another Compose project name with the two published ports moved by an override file (the owner's running copy was not touched):

- The test the job is measured by exists and passes: `test_seconds_10_to_20_of_an_uploaded_video_are_exported_as_ten_seconds_with_video_and_audio` uploads a generated 22 second video through the API, lets the worker process it, asks for a clip of seconds 10 to 20, lets the worker export it, and finds the file in the storage within half a second of 10 seconds under ffprobe, with a video and an audio stream. A second test of the same name pattern checks the cut itself (`make_clip`).
- `docker compose up -d --wait` exit 0 with five services; health 200 through both ports.
- `docker compose run --rm backend pytest -q`: 212 passed. `docker compose run --rm frontend-test`: 92 passed. Type check clean.
- By request through the frontend port of that running copy: a 22 second 1280x720 video was uploaded and processed, a clip of seconds 10 to 20 was created and was ready ten seconds later; the downloaded file measures 10.0 seconds under ffprobe, has H.264 video and AAC audio and no tag of the original, arrives as an attachment named after the clip, and answers a byte range with 206.
- The page check, run from the fresh clone: `PAGE CHECK PASSED`.
- Before that, in a scratch copy, the supervisor ran the same walk in Chromium, WebKit and Firefox and read the screenshots: the layout holds at desktop and at phone width, and phone footage plays upright. This is the first time an agent has seen the page.

Not done, and why:

- **The owner's running copy still runs the job 2 code.** It holds two real videos now (one of 3 GB), so the supervisor did not rebuild it without asking: a rebuild restarts the backend and the worker and applies migration 0003 to that database. `docker compose up -d --build --wait` in the project folder does it.
- A clip cannot be renamed, changed or deleted, and the editor has buttons and a bar rather than draggable handles (decisions 24 and 26). Both are in the README.
- Seen in the owner's copy, not part of this job: processing the 3 GB video (five minutes of 1080p at about 79 Mbit/s) took 19 and a half minutes on this machine. The preview is encoded on the CPU with tone mapping when needed. If that is too slow for real use, it is worth a task in a later job (for example a faster preset, or making the thumbnail available before the preview is finished).
- From job 2, still open: FastAPI's `/docs` page on port 8000 loads a script from a public CDN; an interrupted upload leaves a row that cannot be removed.
