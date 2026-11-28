# J004: Suggested moments: sound and scenes

Status: DONE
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
Closed on 2026-11-28 by S-20261128-1715. Delivered on branch `job/J004-moments`, 16 tasks (040, 041, 043 to 056; 042 merged into 041 before any spec), all accepted on the first attempt.

- **Analysis after upload:** when processing makes a video ready, it queues an `analyse_video` job in the same transaction. The worker reads the preview (same timeline, upright, standard colour, cheaper to decode): scene changes with ffmpeg's `scdet`; the sound decoded once to 16 kHz mono and measured half a second at a time for level and spectral flatness; speech transcribed on the CPU by faster-whisper 1.2.1 with the multilingual `base` model, which is downloaded into the image at build time at a fixed revision (the app runs with downloads switched off). No sound, transcript or search leaves the machine.
- **Candidates:** pure, tested rules turn loud parts, crowd-like noise (cheering, applause or laughter: loud and noise-like; no model), speech and scene changes into at most 12 ranked candidates per video, 3 to 30 seconds long, each with a score and a plain-language reason (decisions 28 and 29). The suggestion and the person's adjustment are stored side by side.
- **Decisions:** in the video panel, under the player, a bar shows each candidate over the video's length and a list shows them by rank with Play, Dismiss or Restore, start and end fields with "Save times", and "Accept and export", which makes a clip exactly as the editor does. Every decision is saved at once. Videos analysed before, or whose analysis failed, get "Find moments" or "Try again".
- **Search:** a field above the library searches all transcripts (Postgres full text, `simple` configuration, so it works for any language); a match opens the video at the words.
- **Failure isolation:** each video's analysis is its own job; a failed analysis marks only that video's analysis failed, with the reason, and the video stays playable and cuttable.
- **Tests:** 332 backend tests and 139 frontend tests (from 212 and 92); the page check gained a third walk through moments and search. README, project facts in `AGENTS.md`, decisions 28 to 33, the coder guide and the coaching notes are current.

Checked against "Done when", from a fresh clone of the branch at 1bb3c36 with all four images built without cache (six minutes), under the Compose project `momentsverify` with the published ports moved to 18000 and 18080 (the owner's running copy was not touched):

- `test_the_known_loud_segment_of_a_generated_video_becomes_a_candidate` uploads a generated 30 second video with a loud tone from 12 to 16 seconds, lets the worker process and analyse it, and finds exactly one candidate overlapping that segment, with "Loud:" in its reason. Passed.
- `test_dismissing_a_moment_is_saved_and_survives_a_restart` passed; and in the running copy, by request through the API: the same generated video was uploaded, processed and analysed in 18 seconds (three candidates: 1.8 to 7.0, 9.0 to 17.0, 19.0 to 25.0), the second was dismissed, `docker compose restart backend worker` was run, and after the restart the moment read back as `dismissed` and the other two as `suggested`. The search for "dolphins" found the words at 2.8 seconds.
- `test_analysis_of_one_video_can_fail_without_blocking_the_others`: one video's preview is removed, its analysis fails for good, and the other video's analysis, queued after it, succeeds in the same worker run. Passed.
- `up -d --wait` exit 0 with five services; health 200 through both ports. `pytest -q`: 332 passed in 282 seconds. Frontend: 139 passed. Type check exit 0.
- The page check from the clone: `PAGE CHECK PASSED` (the moments walk: three moments found, the bar moved the player to the moment, the dismissal still there after a reload, the accepted moment exported, the search opened the video at 2.8). Its copy and the verify copy were removed with their volumes and images.

Not done, and why:

- **The owner's running copy still runs the job 3 code** and holds their videos. A rebuild (`docker compose up -d --build --wait`) restarts backend and worker, applies migration 0004, downloads the speech model once (about 145 MB) and makes the backend image about 1.8 GB. Their existing videos are not analysed by themselves: each has a "Find moments" button. Note that the image names `moments-backend`, `moments-worker` and `moments-frontend` were rebuilt from this branch during review, so a plain `docker compose up -d` would also start the new code.
- **Scores on generated sound all reach 100**, because its loud parts are about 30 dB above a near-silent median; the ranking then only orders by start. Real footage will spread more, but this has not been seen yet. Worth looking at with the owner's videos; job 5 re-ranks with a vision model anyway.
- **Crowd noise is a heuristic** (loud and noise-like); wind or traffic can be suggested as cheering. The reason says "cheering, applause or laughter" without claiming which. A sound classifier was ruled out for its size (decision 28).
- **One worker runs every job**, so an export asked for while a long video is analysed waits (about a quarter of the video's length).
- From earlier jobs, still open: processing a 3 GB video took 19 and a half minutes; `/docs` loads a script from a public CDN; an interrupted upload leaves a row that cannot be removed; clips cannot be renamed or deleted.
