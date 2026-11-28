Written: 2026-11-28T19:16Z by S-20261128-1457
Working tree: branch task/047-moments-api from job/J004-moments (046 merged); spec 047 committed. A coder run of 047 may be in progress (see `.coddy-agent/run.lock`).
Main directive seen: 2026-11-28 (lists Moments; says stop and ask after 1 job)
Project directive seen: 2026-11-28

## Do next
1. Review task 047 (attempt 1), then run the full backend suite with the skill `coddy-review` once the run has ended; the reference copy is in the session scratch folder `ref` (Compose project `momentsref`).
2. Then 048 and 049: their specs are written in the session scratch folder (`t048-filled.md`; 049 still to fill from `t049.md`) with references in `ref`. Then the tasks after 049 in `JOB.md`, in order. Each design question is settled in decisions 28 to 33; the facts measured in scratch are in the journal's first entry.

## How the work is done here
- See the same section in `.coddy-agent/jobs/J002-library/NEXT.md` and `.coddy-agent/jobs/J003-clips/NEXT.md`: no dispatcher, the supervisor runs the coder in the foreground with a 9 minute limit; a scratch copy always gets its own `-p`; the coder's acceptance commands are the build and its own test files, and the supervisor runs the full suite; no `docker compose up` on the owner's copy; every number in a record comes from a command.

## Tried and ruled out
- Everything listed in the `NEXT.md` of jobs 1 to 3 still holds.
- faster-whisper's own file decoding with PyAV 19 (TypeError on `metadata_errors`): pass float32 arrays instead, pin `av<19`.
- The `small` Whisper model as default: about real time on this machine.

## Open questions for a human
- none
