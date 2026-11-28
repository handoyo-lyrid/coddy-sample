Written: 2026-11-28T17:15Z by S-20261128-1457 (rollover: ten tasks accepted, continuous mode)
Working tree: branch job/J004-moments at "J004: rollover checkpoint", clean, all accepted tasks (040, 041, 043 to 050) merged. No coder running, no `.coddy-agent/run.lock`. The owner's five services are running and untouched; their copy still runs the job 3 code.
Main directive seen: 2026-11-28 (lists Moments; says stop and ask after 1 job)
Project directive seen: 2026-11-28
Supervisor: the owner set Opus 5.5 (`claude-opus-5-5`) at effort high for this job, in conversation, under the profile name `supervisor-default` (see `JOB.md`, Settings).

## Do next
1. Dispatch task 051 (`.coddy-agent/tasks/051-frontend-moment-list.md`, spec committed, written from the reference). Expected: 126 frontend tests, type check clean, the style block found once. The reference files are in the session scratch folder of S-20261128-1457 (`<CODDY_HOME>/scratch/S-20261128-1457/ref`, a clone with its own Compose project `momentsref` and ports 18000 and 18080 via `../ports.yaml`); if that folder is gone, review against the spec.
2. Then task 052 (`.coddy-agent/tasks/052-frontend-panel-moments.md`, spec committed): the panel; expected 129 frontend tests and `docker compose build frontend` exit 0.
3. Then task 053, search in the library: a search field above the library list (`Library.tsx`), results with file name, time and words; a click opens that video's panel with the player at that time (a `startAt` prop on `VideoPanel` that sets `currentTime` once the metadata has loaded). Uses `searchTranscripts` from `moments.ts`. Write a reference in scratch first.
4. Then task 054, the page check (`e2e/check.mjs`): extend the walk with a generated video that has a loud part, wait for its moments, dismiss one, accept one, search for a spoken word. Read the screenshots, including the bar of marks at desktop and phone width. A phone-sized test clip must not need the speech model to pass.
5. Then task 055, the README (moments, search, the model in the image and its download at build time, the bigger image, analysis time, `TRANSCRIBE_THREADS`), the project facts in `AGENTS.md`, the scorecard row in `.coddy-agent/COACHING.md`.
6. Close the job: verify "Done when" from a fresh clone under another Compose project name (tests, page check, and a restart of backend and worker of that copy with a dismissed moment read back). Do not rebuild the owner's copy without asking; when asked, tell them the first build downloads the speech model (about 145 MB) and the image grows to 1.8 GB, and that their two videos can be analysed with "Find moments".

## How the work is done here
- See the same section in `.coddy-agent/jobs/J002-library/NEXT.md` and `.coddy-agent/jobs/J003-clips/NEXT.md`: no dispatcher; the supervisor runs the coder in the foreground with a 9 minute limit; a scratch copy always gets its own `-p`; the coder's acceptance commands are the build and its own test files, and the supervisor runs the full suite; no `docker compose up` on the owner's copy; every number in a record comes from a command, the time included (`date -u`).
- Start the coder with standard input closed: `opencode run ... < /dev/null`. Without it the CLI waited for input, printed nothing and never created its session (041 and 043).
- The backend suite takes about seven minutes now (332 tests; speech tests load the model). Run it in the background while writing the next spec.
- Scratch helpers of S-20261128-1457 (all in its scratch folder): `fill.py` fills a spec template's `{{file:path}}` from the reference copy; `dispatch.sh <task> <attempt>` takes the lock, runs the coder, logs the run and removes the lock.
- Long texts with quotes and backticks are written with the file tool, not a shell heredoc (the heredoc failed twice in this session).

## Tried and ruled out
- Everything listed in the `NEXT.md` of jobs 1 to 3 still holds.
- faster-whisper's own file decoding with PyAV 19 (TypeError on `metadata_errors`): arrays are passed instead and `av<19` is pinned.
- The `small` Whisper model as default: about real time on this machine.
- A spectral flatness threshold of 0.1 for crowd noise with random noise in the fixture: one window measured 0.099. Fixture seeded, threshold 0.05.
- One frontend task for the list and the panel together: five files, too much for one nine-minute run; split into 051 and 052.
- `.moment-mark` alone as a selector: `.player button` outranks it; the rules use `.moment-bar .moment-mark`.

## Open questions for a human
- none
