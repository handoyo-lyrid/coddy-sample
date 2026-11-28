Written: 2026-11-28T08:09Z by S-20261128-0643
Working tree: branch task/037-page-check, clean, at the commit "037: spec" on top of ce45987 (9 of 11 planned tasks of J003-clips accepted and merged into job/J003-clips; `main` is at c62064b, jobs 1 and 2)
Main directive seen: 2026-11-28 (lists Moments; its Updated line still says "by setup"; it says stop and ask after 1 job, and the owner said in conversation on 2026-11-28 to start job 3)
Project directive seen: 2026-11-28

## Do next
1. Dispatch task 037-page-check (`agent/tasks/037-page-check.md`), attempt 1, coder profile `coder-default`, coder session `ses_coddy037pagecheck`. There is no dispatcher: follow the skill `coddy-dispatch-coder` section 5, in the foreground, limit 9 minutes. If `agent/run.lock` exists and no `opencode-cli run` process is running, the run died: see `SESSIONS.md` "Recover the project". A run that ends at once with `ExceededBudget` means the coder key's spending limit: stop and ask the owner.
2. Review it (skill `coddy-review`): files the spec gives complete must be exactly as given; check the bytes of every changed file including the final newline; read the code as the next person would (ground rule G19); rerun every acceptance command. For 037 compare the seven files and the generated lock file with the copies in `expected` in scratch (`e2e/check.mjs`, `e2e/package.json`, `e2e/Dockerfile`, `compose.e2e.yaml`, `compose.yaml`, `gitignore`, `e2e/package-lock.json`), run the page check yourself, look at two screenshots, and make sure the copy `moments-e2e` is gone and the owner's five services were not touched. On accept: commit on the task branch, then `git checkout job/J003-clips` and `git merge --ff-only task/037-page-check`. On a miss: skill `coddy-coach-coder` before dispatching again.
3. Continue with the task list in `JOB.md`, in the order of the table. After 037 this session has ten accepted tasks and rolls over (continuous mode): full checkpoint, end line `task-limit`, new session in place. Then 038, the README for job 3 (clips, the export, the API routes, the page check, test counts), the project facts in `AGENTS.md`, the final check from a fresh clone, and closing the job.
4. Read `agent/COACHING.md` before writing a spec: it holds the working method. Standing instructions for the coder are in `agent/CODER-GUIDE.md`. The design of this job is in `agent/DECISIONS.md` entries 23 to 26.
5. Limits: 10 tasks per session with `continuous` on (roll over at the limit, `SESSIONS.md` "Continuous mode"); 20 tasks per job without asking (project directive).
6. When all tasks are accepted: verify the "Done when" list in `JOB.md` from a fresh clone under another Compose project name, with the published ports moved by an override file and a clean build; fill in the scorecard in `agent/COACHING.md`; update `AGENTS.md`; close the job; rebuild the owner's running copy; stop and ask (both directives: the owner reviews each job branch).

## Tried and ruled out
- Everything listed in `agent/jobs/J002-library/NEXT.md` still holds.

## Open questions for a human
- none
