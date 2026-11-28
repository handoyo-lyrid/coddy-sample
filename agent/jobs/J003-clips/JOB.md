# J003: Manual clips: cut and export

Status: OPEN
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
Backend first, each task testable on its own: the `clips` table, the ffmpeg cut, the API to create and list clips, the export job that the existing worker runs, and the route that serves an exported file. Then the frontend: the API client, the editor under the player (mark start and end, name, export), and the list of a video's clips with download. Then a scripted check of the real page in a headless browser, which the directive now grants, and the README. The supervisor verifies the "Done when" list from a fresh clone before closing the job.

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
Not closed yet.
