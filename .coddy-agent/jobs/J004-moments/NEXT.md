Written: 2026-11-28T17:53Z by S-20261128-1715
Working tree: branch job/J004-moments, clean, at the commit "J004: job closed". All 16 tasks (040, 041, 043 to 056) are accepted and merged into it. `main` is at 7f60643 (jobs 1 to 3). No coder running, no `.coddy-agent/run.lock`. Nothing is pushed. No scratch copy is running.
Main directive seen: 2026-11-28 (lists Moments; says stop and ask after 1 job)
Project directive seen: 2026-11-28

## Do next
1. Nothing until the owner has reviewed branch `job/J004-moments`. Job J004 is DONE (see "Outcome" in `JOB.md`). Both directives say to stop and ask after each job; merging into `main` and pushing are not granted.
2. If the owner asks for it: rebuild their running copy from this branch with `docker compose up -d --build --wait` in the project folder. It restarts their backend and worker, applies migration 0004, and the first build downloads the speech model (about 145 MB). Their videos stay; each gets a "Find moments" button.
3. When the owner says to go on: job 5, "Smart ranking with a vision model". Its work queue item says: before starting, stop and ask the owner for the model endpoint and for confirmation that frames may be sent to it. Do that first. Check `settings.json` for job 5's settings.
4. Things job 5 can build on: `backend/app/moments.py` (the candidates and their score), `Moment.signals` (the events behind each candidate), `processing.analyse_video` (where a re-ranking step would go), the moment list in the page.

## How the work is done here
- See the same section in the `NEXT.md` of jobs 2 and 3, plus: start the coder with standard input closed (`< /dev/null`); every time in a record comes from `date -u`; the backend suite takes five to seven minutes, so run it in the background while writing the next spec; long records are written with the file tool, not a shell heredoc.

## Tried and ruled out
- Everything listed in the `NEXT.md` of jobs 1 to 3 still holds.
- faster-whisper's own file reading with PyAV 19 (arrays are passed; `av<19` pinned).
- The `small` Whisper model as default: about real time on this machine.
- A flatness threshold of 0.1 for crowd noise: too close to pink noise; 0.05, with a seeded fixture.
- `.moment-mark` as a single-class selector: `.player button` outranks it.

## Open questions for a human
- Review of branch `job/J004-moments`.
- Whether to rebuild the running copy from it now.
- For job 5: the model endpoint, and whether frames may be sent to it.
