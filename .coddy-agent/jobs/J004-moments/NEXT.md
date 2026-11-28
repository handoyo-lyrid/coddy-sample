Written: 2026-11-28T15:20Z by S-20261128-1457
Working tree: branch job/J004-moments, from main 7f60643 plus three housekeeping commits (a7b3f95); the new job files and decisions 28 to 33 are not committed yet. No coder running, no `.coddy-agent/run.lock`.
Main directive seen: 2026-11-28 (lists Moments; says stop and ask after 1 job)
Project directive seen: 2026-11-28

## Do next
1. Commit the job files and decisions with the first task's spec.
2. Build a reference version of task 040 (migration 0004, models `Moment` and `TranscriptSegment`, the three new video columns, the cleanup in `backend/tests/conftest.py`) in a scratch clone under its own Compose project name, then write the spec and dispatch.
3. Then the tasks in `JOB.md` in order. Each design question is settled in decisions 28 to 33; the facts measured in scratch are in the journal's first entry.

## How the work is done here
- See the same section in `.coddy-agent/jobs/J002-library/NEXT.md` and `.coddy-agent/jobs/J003-clips/NEXT.md`: no dispatcher, the supervisor runs the coder in the foreground with a 9 minute limit; a scratch copy always gets its own `-p`; the coder's acceptance commands are the build and its own test files, and the supervisor runs the full suite; no `docker compose up` on the owner's copy; every number in a record comes from a command.

## Tried and ruled out
- Everything listed in the `NEXT.md` of jobs 1 to 3 still holds.
- faster-whisper's own file decoding with PyAV 19 (TypeError on `metadata_errors`): pass float32 arrays instead, pin `av<19`.
- The `small` Whisper model as default: about real time on this machine.

## Open questions for a human
- none
