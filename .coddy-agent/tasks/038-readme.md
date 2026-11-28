# 038: README for clips

## Goal
`README.md` describes the system as it is now: a person can cut clips out of a video and download them, and a page check in a real browser exists. Today the README still describes the state before that work. Every fact needed is given below and has been checked; the task is to write it up clearly.

## Context
- You change one file, `README.md` at the repository root. You change no code and run no containers except for the acceptance commands, which only read the file.
- Write for a person who is new to the project and comfortable with a terminal. Plain, direct sentences. No marketing language, no emoji, no badges.
- Use only the facts in this spec and what the README already says. Do not add commands, options, URLs, version numbers or features that are not written here. If something seems to be missing, say so in your report; do not fill the gap.
- Sections that this spec does not mention stay exactly as they are: `## Run it`, `## Services`, `## Health check`, `## Configuration`, `## Dependencies` (except for the addition below) and `## Database migrations`.

## Files

### Change `README.md`
The sections keep their order. One section is new: `## Making clips` goes directly after `## Using the library`. Commands go in fenced code blocks, one command per line, exactly as written here.

#### `# Moments` (the introduction)
Keep the first two paragraphs. Replace the third paragraph, which starts with "Current state:", with this fact:

- Current state: the library and manual clips work. A person uploads videos from the browser, plays them, marks a start and an end, names the moment, and exports it as a short MP4 that can be downloaded. Suggested moments come in later work.

#### `## Requirements`
Add one line to the list:

- The optional page check (see Tests) needs another 3.7 GB for its browser image.

#### `## Using the library`
One change: step 5 of the numbered list ("A video that is ready has a Play button. The player shows the preview, not the original.") gets one more sentence at its end: "Play opens a panel with the player, the clip editor and the clips of that video." Everything else in the section stays as it is.

#### `## Making clips` (new)
Write these facts as a short numbered list of steps followed by a few paragraphs or lists:

Steps:

- Press Play on a video. Under the player is the clip editor, "New clip".
- Move the player to where the clip should begin and press "Set start". Move it to where the clip should end and press "Set end". The two number fields show the marks in seconds and let you correct them by tenths of a second. The bar above them shows which part of the video is marked.
- Type a name for the moment and press "Export clip". A clip needs a name and must be at least half a second long; the editor says so and keeps the button disabled until both are true.
- The clip appears under "Clips of this video" with "Exporting..." next to it. The worker makes the file in the background and the list updates by itself. When the clip is ready it has a Download link.

What an exported clip is:

- An MP4 with H.264 video and AAC stereo sound, at most 1920 pixels on its longer side and at most 60 frames per second, with the index at the front of the file. This is what phones and messaging apps play without converting.
- It is cut from the original, not from the preview, and encoded anew. That makes the cut exact to the frame.
- HDR video is converted to standard colours, and video that a phone recorded sideways comes out upright.
- It carries no metadata of the original. A phone's file can contain the place where it was recorded; a clip is made to be passed on.
- The original is only read. Every clip is a new file in the object storage.
- If an export fails, the clip's row shows "Failed:" and the reason.

Known limits, as a list of their own: a clip cannot be renamed, changed or deleted yet (make another one instead); the list shows the newest 200 clips of a video.

#### `## API`
Add these four rows at the end of the table:

| Method and path | What it does |
|---|---|
| `POST /api/clips` | Creates a clip and queues its export. The body is JSON with `video_id`, `name`, `start_seconds` and `end_seconds`. Answers 201 with the clip. Answers 409 if the video is not ready, and 422 with a sentence that says why if the name is empty, the start is past the end of the video, or the clip would be shorter than half a second. An end past the end of the video is moved to the end. |
| `GET /api/clips` | The clips, newest first, as `{"items": [...], "total": N}`. Query parameters: `video_id` (only the clips of that video), `limit` (1 to 200, default 50) and `offset`. |
| `GET /api/clips/{id}` | One clip. |
| `GET /api/clips/{id}/file` | The exported MP4 of a ready clip. It supports `Range` requests. With `download=true` it is sent as an attachment named after the clip. |

Add below the existing sentence about a video's `status`: a clip's `status` is `processing`, `ready` or `failed`. A failed clip carries the reason in `error`.

#### `## Tests`
Keep the commands that are there. Change the numbers and add a part about the page check:

- Backend: 212 tests (it said 130). They take about a minute and a half on an idle machine, and longer while the app is processing videos.
- Frontend: 92 tests (it said 53).
- New, after the rebuild command, under a line such as "Page check": a real browser without a window walks through the app: it uploads a video, plays it, marks and exports a clip, downloads it, and looks at the status view, in Chromium and in WebKit (the engine of Safari). It saves a screenshot after every step to the folder `e2e/out`. It runs against a copy of the app that has its own database and object storage and publishes no ports, so it never touches your videos and can run while the app is in use. Run it:

  ```
  docker compose -p moments-e2e -f compose.yaml -f compose.e2e.yaml run --build --rm page-check
  ```

  It prints `PAGE CHECK PASSED` at the end and takes one to three minutes. Then throw the copy away:

  ```
  docker compose -p moments-e2e -f compose.yaml -f compose.e2e.yaml down -v
  ```

  Always type `-p moments-e2e` in both commands. Without it the second command would stop the real app and delete its data.

#### `## Dependencies`
Add at the end, before "Rebuild the images afterwards.":

- Page check: its one dependency, the `playwright` package, is listed with an exact version in `e2e/package.json`. The version must be the same as the version in the image name in `e2e/Dockerfile`. After changing it, regenerate `e2e/package-lock.json`:

  ```
  docker compose run --rm e2e-lock
  ```

#### `## Layout`
Add two entries to the tree, in the same style as the others. After the line for `.env.example`:

```
compose.e2e.yaml      the page check's copy of the app
```

and after the `frontend/` block, before the line for `agent/`:

```
e2e/                  the page check (Playwright)
```

## Constraints
- Markdown only. No HTML tags, no images, no table of contents. ASCII characters only.
- Keep the file under 300 lines.
- Do not copy the actual user names, passwords or keys from `.env.example` into the README.
- Do not create or change any file other than `README.md` and your report. In particular do not change `AGENTS.md`, `.env.example`, `compose.yaml`, `compose.e2e.yaml` or anything under `agent/` except your report.

## Settings
- runMinutes: 9
- reason: this machine has no dispatcher, so the supervisor starts the coder in the foreground, and its tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root. Each of the first eight prints `README.md:` followed by a count; the count must be at least 1 and the exit code 0.

- `git grep --no-index -c "## Making clips" -- README.md`
- `git grep --no-index -c "Set start" -- README.md`
- `git grep --no-index -c "POST /api/clips" -- README.md`
- `git grep --no-index -c "/api/clips/{id}/file" -- README.md`
- `git grep --no-index -c "docker compose -p moments-e2e -f compose.yaml -f compose.e2e.yaml run --build --rm page-check" -- README.md`
- `git grep --no-index -c "docker compose -p moments-e2e -f compose.yaml -f compose.e2e.yaml down -v" -- README.md`
- `git grep --no-index -c "docker compose run --rm e2e-lock" -- README.md`
- `git grep --no-index -c "212 tests" -- README.md`

And these two must find nothing (each prints nothing, exit code 1):

- `git grep --no-index -c "moments-local-only" -- README.md`: proves no default password or key was copied into the README.
- `git grep --no-index -c "130 tests" -- README.md`: proves the old test count is gone.
