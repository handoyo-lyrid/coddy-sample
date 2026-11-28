Written: 2026-11-28T20:30Z by S-20261128-2030 (merge into main on the owner's order)
Working tree: branch main, clean, at the commit "J004: merged into main" (fast-forward of job/J004-moments, on the owner's order of 2026-11-28). All 16 tasks (040, 041, 043 to 056) are accepted and merged into it. `main` now holds jobs 1 to 4. No coder running, no `.coddy-agent/run.lock`. The branch is pushed to `origin` on the owner's order of 2026-11-28 (so another Coddy can continue); `main` is unchanged. No scratch copy is running.
Supervisor for this job: the owner set Opus 5.5 (`claude-opus-5-5`) at effort high in conversation (see `JOB.md`, Settings). On another Coddy, start the session with the profile and effort the owner names there.
Main directive seen: 2026-11-28 (lists Moments; says stop and ask after 1 job)
Project directive seen: 2026-11-28

## Do next
1. Job J004 is DONE and merged into `main` by the owner's order. Whether `main` is pushed to `origin` is the owner's call; check `git log origin/main` before assuming. Both directives say to stop and ask after each job; merging and pushing are not granted to agents without the owner's order.
2. If the owner asks for it: rebuild their running copy from this branch with `docker compose up -d --build --wait` in the project folder. It restarts their backend and worker, applies migration 0004, and the first build downloads the speech model (about 145 MB). Their videos stay; each gets a "Find moments" button.
3. Movement as a signal (asked by the owner after the job closed, not part of any job yet): measured on the owner's two videos, results in the journal entry of S-20261128-1810, the script in `measure_motion.py` in this folder. Shift-only camera compensation is not enough for hand-held phone footage. Waiting for the owner: (a) whether the spans found in their video B (4:51.6 to 4:53.1 and 4:54.6 to 4:57) are real action, and (b) whether to try compensation for rotation and zoom (ffmpeg's `vidstabdetect`, already in the image, or OpenCV, a new dependency) or to leave action to job 5. Any work on it needs a task or a job the owner names; the thumbnails of that measurement exist only on the first Coddy (win-238a34oq6i5) and are never committed.
4. When the owner says to go on: job 5, "Smart ranking with a vision model". Its work queue item says: before starting, stop and ask the owner for the model endpoint and for confirmation that frames may be sent to it. Do that first. Check `settings.json` for job 5's settings.
5. Things job 5 can build on: `backend/app/moments.py` (the candidates and their score), `Moment.signals` (the events behind each candidate), `processing.analyse_video` (where a re-ranking step would go), the moment list in the page.

## How the work is done here
- See the same section in the `NEXT.md` of jobs 2 and 3, plus: start the coder with standard input closed (`< /dev/null`); every time in a record comes from `date -u`; the backend suite takes five to seven minutes, so run it in the background while writing the next spec; long records are written with the file tool, not a shell heredoc.

## Tried and ruled out
- Everything listed in the `NEXT.md` of jobs 1 to 3 still holds.
- faster-whisper's own file reading with PyAV 19 (arrays are passed; `av<19` pinned).
- The `small` Whisper model as default: about real time on this machine.
- A flatness threshold of 0.1 for crowd noise: too close to pink noise; 0.05, with a seeded fixture.
- `.moment-mark` as a single-class selector: `.player button` outranks it.

## Open questions for a human
- Whether to push `main` (if not done yet).
- Whether to rebuild the running copy from it now.
- For job 5: the model endpoint, and whether frames may be sent to it.
- Movement: see "Do next" 3.
