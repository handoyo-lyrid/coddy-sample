# Coaching notes

The supervisor's record of how the coder performs on this project and what has been done about it. Later supervisor sessions read this before writing specs. The coder does not read this file; what the coder needs goes in `CODER-GUIDE.md`.

This file was started in session S-20261128-0447, when the framework moved to version 0.4. Everything about tasks 001 to 019 was written from the job journals.

## How to brief this coder

What makes specs succeed here. Update when you learn something, and remove what stops being true.

- Try it first. Before a spec is written, the supervisor tries every unfamiliar fact, and usually a throwaway reference version of the change, in scratch (a second clone under another Compose project name has its own database and object store). Every task so far was briefed this way and every one passed on the first attempt.
- Give configuration files and test files complete, to be copied exactly. Describe the implementation by behaviour: fixed names and signatures, the steps in order, a table of cases for anything with branches. The coder writes the implementation; it does not design it.
- Acceptance commands must not depend on the shell. The coder's shell is PowerShell: no pipes, redirection, `&&` or quoting tricks. `docker compose ...` commands and `git grep --no-index -c "text" -- file` have worked everywhere.
- Put `runMinutes: 9` in every spec while the machine has no dispatcher (the supervisor's tool holds a foreground command for ten minutes at most). Runs have taken one to three and a half minutes.
- Standing instructions (containers only, rebuild before testing, file tool, no byte-order mark, no git, no `docker compose down`) are in `CODER-GUIDE.md` since task 020. Do not repeat them in specs; name the files and the facts of the task.
- Size that has passed first time: up to about five files, one given test file of up to 180 lines, and up to about 200 lines of the coder's own code. The upload API as one task was judged too large before dispatch and became tasks 013 and 014.
- For every spec that gives a fixture or a cleanup step, ask: what does this delete, and where? The supervisor's own spec for task 013 gave a fixture that emptied the application's database and bucket (fixed in task 019).
- In review, check the bytes of every changed file (byte-order mark, carriage returns, non-ASCII, final newline). The coder's file tool sometimes fails and it falls back to the shell.

## What needs more than the default

Kinds of task that needed higher effort, a stronger profile, or the supervisor.

- Nothing so far. All 19 tasks ran on `coder-default` at its default effort.

## Diagnoses

One line per missed attempt, newest last. None of these was a rejected attempt; they are results the supervisor had to touch, and the supervisor's own miss.

| Date | Task | Attempt | What went wrong | Cause | What changed |
|---|---|---|---|---|---|
| 2026-11-28 | 003 | 1 | `backend/requirements.in` was saved with a byte-order mark; the supervisor removed three bytes and accepted | coder habit (file written through the Windows shell) | every spec forbade a byte-order mark and review checks the bytes; now guide "Always" 3 and 4 |
| 2026-11-28 | 013 | 1 | the coder damaged files while editing and used git to restore them, against its rule C6; the result was correct and was accepted | coder habit | specs said "do not use git on files"; now guide "Never" 1 |
| 2026-11-28 | 013 | spec | the spec's `clean_library` fixture deleted every video, job and stored object in the application's own database and bucket | spec gap (the supervisor's) | task 019 moved tests to `moments_test` and `moments-test` with a guard; decision 19; briefing line above |
| 2026-11-28 | 016 | 1 | `backend/tests/clips.py` came back with one blank line between two functions and no final newline; the supervisor fixed two characters and accepted | coder habit | guide "Always" 4 and 5 |

## Scorecard

One row per job, updated when the job closes.

| Job | Tasks | Accepted first try | After retry | Rewritten or split | Escalated | Done by supervisor |
|---|---|---|---|---|---|---|
| J001-foundation | 9 | 9 | 0 | 0 | 0 | 0 |
