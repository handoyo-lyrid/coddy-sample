Written: 2026-11-28T08:30Z by S-20261128-0815
Working tree: branch job/J003-clips, clean, at the commit "J003: job closed" on top of 8fb998a. All 11 tasks (029 to 039) are accepted and merged into it. `main` is at c62064b (jobs 1 and 2). No coder running, no `agent/run.lock`. Nothing is pushed.
Main directive seen: 2026-11-28 (lists Moments; says stop and ask after 1 job)
Project directive seen: 2026-11-28

## Do next
1. Nothing until the owner has reviewed branch `job/J003-clips`. Job J003 is DONE (see "Outcome" in `JOB.md`). Both directives say to stop and ask after each job; merging into `main` and pushing are not granted.
2. If the owner asks for it: rebuild their running copy from this branch with `docker compose up -d --build --wait` in the project folder. It restarts their backend and worker and applies migration 0003 to their database; their two videos stay.
3. When the owner says to go on: the next work queue item in `agent/DIRECTIVE.md` is job 4, "Suggested moments: sound and scenes". Its item sets `supervisorEffort: xhigh`: a session running at another effort must not start it (`SETTINGS.md`, "Changing the supervisor"); the owner starts the session with `EFFORT: xhigh`. Open `agent/jobs/J004-...` on a new branch from wherever the owner has put job 3. Decide and record the data model, the API shape and the queue use before the first spec.
4. Read first: `agent/COACHING.md`, `agent/CODER-GUIDE.md`, `AGENTS.md`, `agent/DECISIONS.md` (27 entries).
5. Things job 4 can build on: the queue and its handlers in `backend/app/processing.py` (analysis is a new job kind, queued after `process_video` succeeds), ffmpeg helpers in `backend/app/media.py`, the `clips` table (a candidate moment that a person accepts becomes a clip), `VideoPanel.tsx` (the place for a timeline with candidates), and the page check in `e2e/`.
6. Open points for the owner: processing a 3 GB video took 19 and a half minutes on this machine; `/docs` on port 8000 loads a script from a public CDN; an interrupted upload leaves a row that cannot be removed; a clip cannot be renamed or deleted.

## How the work is done here
- See the same section in `agent/jobs/J002-library/NEXT.md`, plus: a scratch copy always gets its own `-p`; the coder's acceptance commands are the build and its own test files, and the supervisor runs the full suite; no `docker compose up` on the owner's copy while they use it; every number in a record comes from a command.

## Tried and ruled out
- Everything listed in `agent/jobs/J002-library/NEXT.md` still holds.
- Export handlers in a module of their own (circular import with `processing.py`).
- Copying the streams when cutting a clip (cuts only at key frames, decision 25).
- Running the page check against the real app (it uploads videos that cannot be deleted).

## Open questions for a human
- Review of branch `job/J003-clips`.
- Whether to rebuild the running copy from it now.
