Written: 2026-11-28T07:32Z by S-20261128-0643
Working tree: branch task/033-clip-file, clean, at the commit "033: spec" on top of 79fd2aa (4 of 10 planned tasks of J003-clips accepted and merged into job/J003-clips; `main` is at c62064b, jobs 1 and 2)
Main directive seen: 2026-11-28 (lists Moments; its Updated line still says "by setup"; it says stop and ask after 1 job, and the owner said in conversation on 2026-11-28 to start job 3)
Project directive seen: 2026-11-28

## Do next
1. Dispatch task 033-clip-file (`agent/tasks/033-clip-file.md`), attempt 1, coder profile `coder-default`, coder session `ses_coddy033clipfile`. There is no dispatcher: follow the skill `coddy-dispatch-coder` section 5, in the foreground, limit 9 minutes. If `agent/run.lock` exists and no `opencode-cli run` process is running, the run died: see `SESSIONS.md` "Recover the project". A run that ends at once with `ExceededBudget` means the coder key's spending limit: stop and ask the owner.
2. Review it (skill `coddy-review`): files the spec gives complete must be exactly as given; check the bytes of every changed file including the final newline; read the code as the next person would (ground rule G19); rerun every acceptance command. For 033 compare the test file with `expected/test_clip_file.py` in scratch, read the three new functions against the spec's steps, check that `clips.py` is ASCII only, and run the full suite (expect 212 passed). On accept: commit on the task branch, then `git checkout job/J003-clips` and `git merge --ff-only task/033-clip-file`. On a miss: skill `coddy-coach-coder` before dispatching again.
3. Continue with the task list in `JOB.md`, in the order of the table. After 033 the backend of the job is complete. Then the frontend: 034 `frontend/src/clips.ts` (types, `listClips(videoId)`, `createClip`, `clipDownloadUrl`; tests with a fake fetch), 035 the clip editor component, 036 the clip list and the player panel that holds video, editor and list. Then 037, the scripted page check in a headless browser, and 038, the README.
4. Read `agent/COACHING.md` before writing a spec: it holds the working method. Standing instructions for the coder are in `agent/CODER-GUIDE.md`. The design of this job is in `agent/DECISIONS.md` entries 23 to 26.
5. Limits: 10 tasks per session with `continuous` on (roll over at the limit, `SESSIONS.md` "Continuous mode"); 20 tasks per job without asking (project directive).
6. When all tasks are accepted: verify the "Done when" list in `JOB.md` from a fresh clone under another Compose project name, with the published ports moved by an override file and a clean build; fill in the scorecard in `agent/COACHING.md`; update `AGENTS.md`; close the job; rebuild the owner's running copy; stop and ask (both directives: the owner reviews each job branch).

## Tried and ruled out
- Everything listed in `agent/jobs/J002-library/NEXT.md` still holds.

## Open questions for a human
- none
