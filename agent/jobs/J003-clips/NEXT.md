Written: 2026-11-28T08:14Z by S-20261128-0643, at its rollover (ten tasks accepted, continuous mode)
Working tree: branch job/J003-clips, clean, at the commit "J003: rollover checkpoint" on top of 5da4fbf. Tasks 029 to 037 and 039 are accepted and merged into it (10 of 11). `main` is at c62064b (jobs 1 and 2). No coder running, no `agent/run.lock`. Nothing is pushed.
Main directive seen: 2026-11-28 (lists Moments; its Updated line still says "by setup"; it says stop and ask after 1 job, and the owner said in conversation on 2026-11-28 to start job 3)
Project directive seen: 2026-11-28 (the owner had three changes written in: RustFS, nginx, a headless browser image)

## Do next
1. Task 038, the README for job 3 (`agent/tasks/038-readme.md` is not written yet). Facts to give the coder, all checked in this session:
   - What is new for a person: Play opens a panel with the player, the clip editor and the clips of that video. "Set start" and "Set end" take the player's position; two number fields correct the marks by tenths of a second; a bar shows the marked part; a name and "Export clip" send it. The list shows each clip with its part of the video, its size, "Exporting..." or "Failed: ...", and a Download link when ready. A clip must be at least half a second long and have a name.
   - What an exported clip is: MP4, H.264 high profile 8-bit 4:2:0 (CRF 20), at most 1920 pixels on the longer side, at most 60 frames per second at a constant rate, AAC stereo 160 kbit/s when the original has sound, index at the front, HDR tone-mapped, rotation applied, no metadata of the original (a phone's file can carry the place it was recorded). Cut from the original, encoded anew, so the cut is exact. The original is only read.
   - API: `POST /api/clips` (`video_id`, `name`, `start_seconds`, `end_seconds`; 201; 404 unknown video, 409 video not ready, 422 with a sentence for an empty name, a start past the end, a clip under 0.5 seconds; an end past the video's end is moved to the end), `GET /api/clips` (`video_id`, `limit` 1 to 200 default 50, `offset`; `{"items", "total"}` newest first), `GET /api/clips/{id}`, `GET /api/clips/{id}/file` (byte ranges; `download=true` makes it an attachment named after the clip). A clip's `status` is `processing`, `ready` or `failed`.
   - Tests: 212 backend tests (about three minutes while the machine is busy, one and a half when idle), 92 frontend tests. The page check: `docker compose -p moments-e2e -f compose.yaml -f compose.e2e.yaml run --build --rm page-check`, then `docker compose -p moments-e2e -f compose.yaml -f compose.e2e.yaml down -v`; it prints `PAGE CHECK PASSED`, takes one to three minutes, writes screenshots to `e2e/out`, needs the image `mcr.microsoft.com/playwright:v1.65.1-noble` (3.7 GB), and runs against a copy of the app with its own database and storage, never against the real one. Lock helper: `docker compose run --rm e2e-lock`.
   - Known limits to state: a clip cannot be renamed, changed or deleted; no paging beyond the newest 200 clips of a video; the editor has buttons and a bar, not draggable handles.
   - Layout: add `e2e/` (the page check) and `compose.e2e.yaml`.
   Read the README as it is first; say per section what changes, as the spec for task 023 did. Acceptance: `git grep --no-index -c` checks for the new commands and texts.
2. Review 038 by reading the whole README as a newcomer would.
3. Update the project facts in `AGENTS.md` (supervisor's own edit): test counts, the new modules (`clips.py`, the two handlers in `processing.py`, `make_clip` in `media.py`, `clips.ts`, `ClipEditor.tsx`, `ClipList.tsx`, `VideoPanel.tsx`, `e2e/`), the page check command, 27 decisions.
4. Verify the job's "Done when" list in `JOB.md` from a fresh clone under another Compose project name with a clean build (ports moved with an override file, as in job 2; always pass `-p` in a scratch copy): `up -d --wait`, both test commands, the type check, the page check, and one clip made through the frontend port by request. Fill in the scorecard in `agent/COACHING.md`. Close the job (`Status: DONE`, "Outcome"). Then ask the owner before rebuilding their running copy: they are using it (two real videos, one of 3 GB), and a rebuild restarts their backend and worker and applies migration 0003 to their database. Stop and ask: the owner reviews each job branch; merging into `main` and pushing are not granted.

## How the work is done here
- No dispatcher: the supervisor starts each coder run by hand, in the foreground, limited to 9 minutes (skill `coddy-dispatch-coder` section 5). Coder session names: `ses_coddy` plus the task ID without punctuation. The helper scripts of a session live in its scratch folder and are rewritten for each session.
- The coder's key has a spending limit per 24 hours that only the owner can change. A run that ends at once with `ExceededBudget` means: stop and ask.
- Before a spec is written, the supervisor tries a reference version in a scratch clone under another Compose project name. Files given complete are checked for non-ASCII bytes before they go into a spec.
- The coder gets the build and the test files of its task as acceptance commands; the supervisor runs the full suite in review. No `docker compose up` on the owner's copy while they use it.
- Review: compare given files byte for byte, check the bytes of every changed file including the final newline, read the code and every reason given in a comment, rerun every acceptance command.
- Every number in a journal entry comes from a command, not from memory.

## Tried and ruled out
- Everything listed in `agent/jobs/J002-library/NEXT.md` still holds.
- Export handlers in a module of their own: a circular import with `processing.py`, which registers them; they live in `processing.py`.
- Copying the streams when cutting a clip: can only cut at key frames (decision 25).
- The supervisor's own browser tool for looking at the page: it needs the owner to choose a browser each time. The headless browser image does it without anyone (decision 27).
- Running the page check against the real app: it uploads videos that cannot be deleted.

## Open questions for a human
- none that block. When the job is closed: whether to rebuild the owner's running copy from the job 3 branch.
