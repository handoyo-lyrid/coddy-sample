Written: 2026-11-28T06:23Z by S-20261128-0447
Working tree: branch job/J002-library, clean, at the commit "J002: job closed" on top of 0dc6c55. All 19 tasks (010 to 028) are accepted and merged into it. `main` is at 6bd78f6 (job J001). No coder running, no `agent/run.lock`.
Main directive seen: 2026-11-28 (lists Moments; its Updated line still says "by setup"; it says stop and ask after 1 job)
Project directive seen: 2026-11-27

## Do next
1. Nothing until the owner has reviewed branch `job/J002-library`. Job J002 is DONE (see "Outcome" in `JOB.md`). Both directives say to stop and ask after each job; merging into `main` and pushing are not granted.
2. When the owner says to go on: the next work queue item in `agent/DIRECTIVE.md` is job 3, "Manual clips: cut and export". Open `agent/jobs/J003-...` from the framework's job template, on a new branch `job/J003-...` created from wherever the owner has put job 2 (`main` if it was merged, otherwise ask). Decide and record the data model, the API shape and the queue use for clips before the first spec (project directive, notes to the supervisor).
3. Read first: `agent/COACHING.md` (how to brief the coder, the scorecard), `agent/CODER-GUIDE.md` (what the coder is told on every task), `AGENTS.md` (project facts and commands), `agent/DECISIONS.md` (22 entries).
4. Things job 3 can build on: the queue (`backend/app/jobqueue.py`, a new job kind is a handler in `backend/app/processing.py`), ffmpeg helpers in `backend/app/media.py`, delivery with byte ranges in `backend/app/delivery.py`, the test clips in `backend/tests/clips.py`, and the frontend's `videos.ts` and `Library.tsx`.
5. Open points the owner may want in job 3 or later: the page has not been seen in a browser by an agent; `/docs` on port 8000 loads a script from a public CDN; an interrupted upload leaves a row that cannot be removed; no paging beyond 200 videos.

## How the work is done here
- No dispatcher on this machine: the supervisor starts each coder run by hand, in the foreground, limited to 9 minutes (skill `coddy-dispatch-coder` section 5). Coder session names: `ses_coddy` plus the task ID without punctuation.
- The coder's key has a spending limit per 24 hours that only the owner can change. A run that ends at once with `ExceededBudget` means: stop and ask.
- Before a spec is written, try a reference version in scratch: a second clone under another Compose project name, with the published ports moved by an override file (`ports: !override`), does not disturb the owner's running copy.
- Review: compare given files byte for byte, check the bytes of every changed file including the final newline, read the code as the next person would, rerun every acceptance command. For a documentation-only task, compare the syntax trees with docstrings removed.

## Tried and ruled out
- Everything listed in `agent/jobs/J001-foundation/NEXT.md` still holds (no MinIO, no one-shot migration service, `httpx2` not `httpx`, tests from the built image, no fixed upstream in nginx).
- Tagging an HDR test clip with `-color_trc` and friends alone: libx265 leaves the stream untagged. The tags must also go in `-x265-params`.
- A static ffmpeg build from a third party: ruled out in decision 15.
- Running backend tests against the application's database and bucket: ruled out in decision 19.
- Giving the worker service the backend's image name instead of its own `build`: ties `compose.yaml` to the project name.
- Forbidding the coder the shell for writing files: its model sometimes cannot call its editing tool at all (`agent/COACHING.md`).
- Unmounting the library view when the status view is shown: loses a running upload's progress (decision 22).

## Open questions for a human
- Review of branch `job/J002-library`, and the three proposed changes to the directive in `JOB.md`.
- Whether an agent may use a headless browser image, or which browser to use, so that pages can be looked at.
