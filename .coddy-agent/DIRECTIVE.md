# Project directive: Moments

Updated: 2026-11-28 by the owner (three changes written in by the supervisor on the owner's order in conversation: RustFS instead of MinIO, nginx and a headless browser image in the grants; folder path changed from `agent` to `.coddy-agent` and job 4's effort setting moved to `settings.json`, by the setup assistant on the owner's order)

What to build in this project, and the rules that apply inside it. It lives in the project repository at `.coddy-agent\DIRECTIVE.md` and travels with the code. The supervisor reads it when it starts work on this project and rereads it at every checkpoint. Agents never edit this file.

Nothing about the machine goes here. Which Coddy works on this project, and when, is decided in that Coddy's main directive.

## Mission

Build **Moments**: a self-hosted web app that takes raw holiday videos, suggests the moments worth sharing, and lets a person review, trim and export them as short clips.

It is also the first real project for the Coddy framework, so how the work goes matters as much as what gets built.

## What the owner has decided

- **The app suggests, a person decides.** "Important" is personal. The app proposes ranked candidate moments with a reason for each; nothing is exported until a person accepts it.
- **Everything runs locally.** One `docker compose up` starts the whole system. No cloud services.
- **Four parts:** a relational database (Postgres), S3-compatible object storage (RustFS; the official MinIO images can no longer be pulled), a backend with background workers, and a web frontend.
- **Preferred stack:** Python for the backend and workers, React with TypeScript for the frontend, ffmpeg for all video work. The supervisor may propose something else before job 1 starts, by stopping and asking with its reasons. After job 1 the stack is fixed.
- **Single user, no accounts.** The app listens on localhost only. Do not add sign-in, sharing links or multi-user features unless a later directive asks.

## Work queue

In priority order. One item is one job. The supervisor works on the first item that is not done.

1. **Foundation**
   - Outcome: a running skeleton. Docker Compose starts Postgres, MinIO, the backend and the frontend. The database has migrations. The frontend shows a status page reporting whether the backend, database and object storage are reachable. A README explains how to run and test.
   - Done when: `docker compose up -d --wait` exits 0; `GET /api/health` returns 200 and reports the database and storage as ok; the backend and frontend test commands both pass from a clean clone.

2. **Library: upload and browse**
   - Outcome: a person can upload videos of several gigabytes from the browser without the backend holding the file in memory. Originals go to object storage. For each video the app records duration, resolution and recording time, makes a poster thumbnail, and makes a browser-playable preview. The library page lists videos and plays them.
   - Done when: an automated test uploads a generated sample clip, then finds it in the library API with correct duration, a thumbnail and a playable preview; phone-style input (HEVC, rotated, variable frame rate) is covered by at least one test.

3. **Manual clips: cut and export**
   - Outcome: on a video's timeline a person marks a start and an end, names the moment, and exports it as an MP4 that plays on phones and in messaging apps. Exported clips are stored in object storage and can be downloaded. Originals are never changed.
   - Done when: an automated test cuts seconds 10 to 20 of a sample clip and the exported file's duration, checked with ffprobe, is within half a second of 10 seconds; the clip has video and audio.

4. **Suggested moments: sound and scenes**
   - Outcome: after upload, a background job analyses each video and proposes candidate moments from scene changes, loudness and laughter or cheering, and speech (transcribed locally, and searchable). Each candidate has a start, an end, a score and a plain-language reason. The timeline shows the candidates; a person can accept, adjust or dismiss each one, and the decision is saved.
   - Done when: analysing a generated fixture with a known loud segment produces a candidate overlapping that segment; dismissing a candidate survives a restart; analysis of one video can fail without blocking the others.

5. **Smart ranking with a vision model**
   - Outcome: for each candidate, the app samples a few frames and asks a vision-capable model to describe and rate them, then combines that with the scores from job 4. The description is shown with the candidate. The feature is off unless a model endpoint is configured.
   - Done when: with a stub endpoint in tests, candidates are re-ranked and show a description; with no endpoint configured, the app behaves exactly as after job 4.
   - Before starting: stop and ask the owner for the model endpoint and for confirmation that frames may be sent to it.

6. **Highlight reel**
   - Outcome: a person selects accepted moments, orders them, and exports one combined video, in the original shape or cropped to vertical for phones.
   - Done when: an automated test joins three clips and the result's duration equals the sum of the parts within one second.

## Constraints

- **Privacy.** The videos are personal. No video, frame, audio or transcript leaves the machine, except frames sent to the one model endpoint the owner configures for job 5. No analytics or telemetry of any kind.
- **No real media in the repository.** Tests generate their own small clips with ffmpeg (test pattern and tone). If a `samples\` folder exists it holds the owner's real videos for manual checks: read them, never copy, commit or upload them.
- **Originals are read-only.** The app never modifies or deletes an uploaded original. Every cut is a new file.
- **Nothing installed on the machine.** ffmpeg, language runtimes and services run in containers. Dependencies are pinned and live inside the project.
- **Works without a GPU.** Analysis must complete on CPU. Anything model-based is optional and degrades cleanly when unavailable.
- **Streams, not buffers.** Never read a whole video into memory.
- **Secrets.** Configuration comes from a `.env` file that is not committed; a `.env.example` with safe local defaults is.
- **Leave it runnable.** Every job ends with the README current and all tests passing from a clean clone.

## Granted

Actions normally reserved for humans (ground rule G11) that agents may take inside this project only.

- Add dependencies a task needs, pinned, each recorded in `.coddy-agent/DECISIONS.md` with a one-line reason.
- Pull public container images for Postgres, RustFS, nginx and language runtimes.
- Pull a public headless browser image (for example Playwright's) and use it for scripted checks of the app's own pages. It loads the local app and nothing else.
- Merge accepted task branches into the job's own branch, `job/JNNN-name`.

Not granted here: merging into `main`, pushing, and anything else in G11. The owner reviews and merges each job branch.

## Limits

- Stop and ask after: each job. The owner reviews the job branch before the next job starts.
- If a job needs more than 20 tasks, stop and ask whether to split it.

## Notes to the supervisor

- Decide and record the data model, the API shape and the job-queue design before writing the first spec of each job. These are yours, not the coder's.
- Phone footage is the normal case, not an edge case: HEVC, HDR, rotation metadata, variable frame rate, long files.
- This is the first real run of the framework. Where a rule is unclear or gets in the way, follow it anyway and note the problem under a "Framework feedback" heading in the job journal.
