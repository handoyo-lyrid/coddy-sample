# J004: Suggested moments: sound and scenes

Status: OPEN
Opened: 2026-11-28 by S-20261128-1457
Source: project directive work queue item "Suggested moments: sound and scenes"
Project directive updated: 2026-11-28
Main directive updated: 2026-11-28

## Settings
- settings file updated: 2026-11-28 by the owner (job 4's setting moved here from the directive by the setup assistant). It sets nothing for this job: the owner removed `J004: supervisorEffort: xhigh` before this job opened (commit 24c2fc4).
- supervisor: set by the owner in conversation on 2026-11-28 when starting this job: "override the default model for this job to Opus 5.5 and effort High". The session runs on `claude-opus-5-5` at effort `high` under the profile name `supervisor-default`, whose own model in `machine.json` is `claude-fable-5-2`. A human speaking directly outranks the settings (`SETTINGS.md`).
- coder: `coder-default` at its default effort, no escalation profiles, `continuous` on (10 tasks per session, then roll over). Machine defaults.

## Goal
After upload, a background job analyses each video and proposes candidate moments from scene changes, loudness and laughter or cheering, and speech (transcribed locally, and searchable). Each candidate has a start, an end, a score and a plain-language reason. The timeline shows the candidates; a person can accept, adjust or dismiss each one, and the decision is saved.

## Done when
- Analysing a generated fixture with a known loud segment produces a candidate overlapping that segment (an automated backend test that runs the real analysis job).
- Dismissing a candidate survives a restart (an automated test that reads the decision back through a new session, and a check by the supervisor that restarts the backend and worker of a scratch copy).
- Analysis of one video can fail without blocking the others (an automated test: one video's analysis fails, another's succeeds, both in one worker run).
- Project constraint for every job: the README is current and all tests pass from a clean clone (`docker compose run --rm backend pytest -q`, `docker compose run --rm frontend-test`, the type check and the page check).

## Approach
Backend first, each task testable on its own: the tables, the three signal readers (audio levels, scene changes, speech), the pure functions that turn signals into ranked candidates, the analysis job that the existing worker runs, the moments API, and transcript search. Then the frontend: the API client, the list of candidates with accept, adjust and dismiss, the timeline in the video panel, and search in the library. Then the page check and the README. The supervisor verifies the "Done when" list from a fresh clone before closing the job.

Decisions: `.coddy-agent/DECISIONS.md` entries 28 to 33. The queue, the worker, the media helpers, the preview of job 2 and the clips of job 3 are reused: a candidate a person accepts becomes a clip.

## Tasks

| ID | Title | Status |
|---|---|---|
| 040 | moments-model: tables for analysis state, moments and transcript segments | accepted |
| 041 | signals: level and noisiness of the sound, and where the picture cuts | accepted |
| 042 | (merged into 041 before any spec: both readers fit one task) | dropped |
| 043 | speech: local transcription with faster-whisper | accepted |
| 044 | moment-events: signals into events | accepted |
| 045 | moment-candidates: events into ranked candidates with reasons | accepted |
| 046 | analyse-job: the analysis job, queued after processing | accepted |
| 047 | moments-api: list, adjust, dismiss and accept moments; start an analysis | accepted |
| 048 | search-api: search the transcripts | accepted |
| 049 | frontend-moments-api: client for moments and search | accepted |
| 050 | frontend-moment-row: one candidate with play, adjust, dismiss, restore and accept | accepted |
| 051 | frontend-moment-list: the candidates and their bar on the timeline | accepted |
| 052 | frontend-panel-moments: the candidates in the video panel (split from 051 before any dispatch) | accepted |
| 053 | frontend-search: a search over what was said | accepted |
| 054 | frontend-library-search: the search in the library, opening a video at the time found (split from 053 before any dispatch) | accepted |
| 055 | page-check: moments in a real browser | accepted |
| 056 | readme: bring the README up to date | accepted |

## Outcome
Filled in when the job closes.
