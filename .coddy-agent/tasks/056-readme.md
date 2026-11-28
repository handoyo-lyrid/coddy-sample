# 056: Bring the README up to date for suggested moments and search

## Goal
`README.md` describes the app as it now is: the suggested moments (what the analysis looks at, what a person can do with each moment, how long it takes, the speech model in the image), the search over what was said, the new API routes, the two new settings, the new test counts, the longer page check and the bigger image.

## Context
- The README is read by the owner and by whoever works on the project next. Every fact below was checked by the supervisor: the counts come from the test runs (332 backend tests, 139 frontend tests), the image size from `docker images` (backend 1.8 GB), the page check's walk from its run.
- The text is given complete for each change, so that the facts stay exactly as checked. Apply the eleven changes in order; each "Replace this text" occurs exactly once in the file now. Do not change anything else in the README, and do not reflow lines.

## Files

### Change `README.md`
Eleven replacements. The text to find and the text to put in its place are each between the lines of four backticks (the backticks are not part of the text).

1. Replace this text:

````markdown
Current state: the library and manual clips work. A person uploads videos from the browser, plays them, marks a start and an end, names the moment, and exports it as a short MP4 that can be downloaded. Suggested moments come in later work.
````

with exactly this:

````markdown
Current state: the library, manual clips and suggested moments work. A person uploads videos from the browser and plays them. The app analyses each video and suggests moments worth sharing, each with a reason; a person accepts, adjusts or dismisses each one. Any part of a video can also be marked by hand. Accepted and marked moments are exported as short MP4 files that can be downloaded. What was said in the videos can be searched. Ranking the moments with a vision model and joining clips into a reel come in later work.
````

2. Replace this text:

````markdown
- The images need about 2.3 GB of disk space, and the image for the frontend tests another 0.5 GB. The backend image alone is about 1 GB, because it contains ffmpeg.
````

with exactly this:

````markdown
- The images need about 3 GB of disk space, and the image for the frontend tests another 0.5 GB. The backend image alone is about 1.8 GB, because it contains ffmpeg, the speech recogniser and its model.
- The first build downloads the speech model (about 145 MB, see "Suggested moments" below). After that, nothing is downloaded while the app runs.
````

3. Replace this text:

````markdown
## Making clips

Steps:

````

with exactly this:

````markdown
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

````

4. Replace this text:

````markdown
| `worker` | the same image as `backend` | Runs the background jobs: for each uploaded video it reads the facts about the file and makes the thumbnail and the preview with ffmpeg. Not reachable from outside Docker. |
````

with exactly this:

````markdown
| `worker` | the same image as `backend` | Runs the background jobs, one at a time: for each uploaded video it reads the facts about the file and makes the thumbnail and the preview with ffmpeg, then analyses it for suggested moments; it also exports clips. Not reachable from outside Docker. |
````

5. Replace this text:

````markdown
| `GET /api/clips/{id}/file` | The exported MP4 of a ready clip. It supports `Range` requests. With `download=true` it is sent as an attachment named after the clip. |
````

with exactly this:

````markdown
| `GET /api/clips/{id}/file` | The exported MP4 of a ready clip. It supports `Range` requests. With `download=true` it is sent as an attachment named after the clip. |
| `GET /api/videos/{id}/moments` | The state of the video's analysis and its suggested moments, best first, as `{"analysis_status": ..., "analysis_error": ..., "items": [...]}`. Dismissed moments are included. |
| `POST /api/videos/{id}/analysis` | Queues the analysis of a ready video that was never analysed or whose analysis failed. Answers 202. Answers 409 if the video is not ready, its analysis is already queued, or it is already analysed. |
| `PATCH /api/moments/{id}` | Saves a decision about a moment. The body is JSON with any of `start_seconds`, `end_seconds` and `status` (`suggested` or `dismissed`). The range follows the rules of a new clip. Answers 409 if the moment is already accepted. |
| `POST /api/moments/{id}/accept` | Accepts a moment: makes its clip and queues the export. The body is JSON with `name` and, optionally, `start_seconds` and `end_seconds`. Answers 201 with `{"moment": ..., "clip": ...}`, and with the same errors as `POST /api/clips`. Answers 409 if the moment is already accepted. |
| `GET /api/search` | Searches what was said. Query parameters: `q` (1 to 200 characters) and `limit` (1 to 100, default 20). Answers `{"items": [...], "total": N}`, each item with `video_id`, `filename`, `start_seconds`, `end_seconds` and `text`, best match first. |
````

6. Replace this text:

````markdown
A clip's `status` is `processing`, `ready` or `failed`. A failed clip carries the reason in `error`.
````

with exactly this:

````markdown
A clip's `status` is `processing`, `ready` or `failed`. A failed clip carries the reason in `error`.

A video's `analysis_status` is null (never analysed), `queued`, `done` or `failed`; a failed analysis carries the reason in `analysis_error`. A moment's `status` is `suggested`, `accepted` or `dismissed`; an accepted moment carries its clip's id in `clip_id`.
````

7. Replace this text:

````markdown
| `UPLOAD_PART_SIZE_BYTES` | `16777216` | Size of one part of an upload in bytes (16 MiB) |
````

with exactly this:

````markdown
| `UPLOAD_PART_SIZE_BYTES` | `16777216` | Size of one part of an upload in bytes (16 MiB) |
| `TRANSCRIBE_THREADS` | `4` | CPU threads the speech recogniser may use |
| `TRANSCRIBE_MODEL_DIR` | `/opt/whisper/base` | Folder of the speech model inside the image. If no model is there, moments are suggested without speech. |
````

8. Replace this text:

````markdown
Backend tests (212 tests, about a minute and a half on an idle machine, and longer while the app is processing videos).
````

with exactly this:

````markdown
Backend tests (332 tests, about five minutes on an idle machine, and longer while the app is processing videos; the speech tests load the model and transcribe).
````

9. Replace this text:

````markdown
Frontend tests (92 tests) and the type check:
````

with exactly this:

````markdown
Frontend tests (139 tests) and the type check:
````

10. Replace this text:

````markdown
A real browser without a window walks through the app: it uploads a video, plays it, marks and exports a clip, downloads it, and looks at the status view, in Chromium and in WebKit (the engine of Safari).
````

with exactly this:

````markdown
A real browser without a window walks through the app: it uploads a video, plays it, marks and exports a clip, downloads it, and looks at the status view, in Chromium and in WebKit (the engine of Safari). Then, in Chromium, it uploads a generated video with speech, a loud part and crowd-like noise, waits for the suggested moments, plays, dismisses and accepts them, and searches for a spoken word.
````

11. Replace this text:

````markdown
It prints `PAGE CHECK PASSED` at the end and takes one to three minutes.
````

with exactly this:

````markdown
It prints `PAGE CHECK PASSED` at the end and takes two to five minutes.
````

## Constraints
- Do not create or change any file other than `README.md` and your report.
- ASCII only, LF line endings, one newline at the end of the file (as it is now).

## Settings
- runMinutes: 9
- reason: this machine has no dispatcher, so the supervisor starts the coder in the foreground, and its tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root. Each must print exactly the line given.

- `git grep --no-index -c "## Suggested moments" -- README.md`: `README.md:1`
- `git grep --no-index -c "Backend tests (332 tests" -- README.md`: `README.md:1`
- `git grep --no-index -c "Frontend tests (139 tests)" -- README.md`: `README.md:1`
- `git grep --no-index -c "POST /api/moments/{id}/accept" -- README.md`: `README.md:1`
- `git grep --no-index -c "TRANSCRIBE_THREADS" -- README.md`: `README.md:1`
- `git grep --no-index -c "Suggested moments come in later work" -- README.md`: prints nothing and exits with code 1 (the old sentence is gone).
- `git grep --no-index -c "about 3 GB of disk space" -- README.md`: `README.md:1`
