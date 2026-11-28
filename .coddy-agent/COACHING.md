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
- Never take the shell away from this coder. Its model sometimes cannot produce a call to its editing tool at all: it means to call `edit` and sends `shell` instead, over and over (task 020, attempts 1 and 2; the session export shows it saying so itself). Writing through the shell is then the only way it can change a file, and the guide gives it a tested pattern. A review note that says "use the editing tool, not the shell" turns this into a BLOCKED report.
- When a run looks odd, export the coder's session (`opencode session export <session id>`, to scratch) and read the reasoning and tool calls. It showed the cause of the task 020 loop in a minute, and what the run cost.
- A limit such as "lines are at most 110 characters" must also hold for the files the spec gives complete; the coder notices the contradiction (task 024) and has to guess which instruction wins.
- Do not put `docker compose up` into acceptance commands while the owner's copy is in use: it recreates their backend and worker from the new image in the middle of their uploads. `docker compose build` and `docker compose run --rm ...` leave running containers alone. Check a running system in a scratch copy under another project name instead.
- The full backend suite takes one and a half minutes on an idle machine and three and a half when the owner's worker is busy. Give the coder the build and the test files of its task as acceptance commands; the supervisor runs the full suite in review. A coder run that includes the full suite came within 90 seconds of the nine minute limit (task 029).
- When a spec fixes an order or a choice, give the reason in the spec. The coder writes a comment for it either way, and without the reason it makes one up (task 035: a comment claimed the backend checks a clip's length before its name). Reasons in comments are claims: check them in review.
- Start the coder with standard input closed (`< /dev/null` in the supervisor's bash). Without it `opencode run` can wait for input that never comes, print nothing and never create its session (task 041 and 043, the first dispatch of each).
- In review, check the bytes of every changed file (byte-order mark, carriage returns, non-ASCII, final newline). The coder's file tool sometimes fails and it falls back to the shell.

## What needs more than the default

Kinds of task that needed higher effort, a stronger profile, or the supervisor.

- Nothing so far. All 28 tasks of jobs 1 and 2 ran on `coder-default` at its default effort.
- Slowest kind of task: documentation added to existing files when the coder's editing tool does not work and it rewrites whole files through the shell (four to six and a half minutes for 15 to 20 docstrings). Keep such a task to about 20 docstrings while the run limit is nine minutes.

## Diagnoses

One line per missed attempt, newest last. None of these was a rejected attempt; the rows up to task 019 are results the supervisor had to touch, and the supervisor's own miss.

| Date | Task | Attempt | What went wrong | Cause | What changed |
|---|---|---|---|---|---|
| 2026-11-28 | 003 | 1 | `backend/requirements.in` was saved with a byte-order mark; the supervisor removed three bytes and accepted | coder habit (file written through the Windows shell) | every spec forbade a byte-order mark and review checks the bytes; now guide "Always" 3 and 4 |
| 2026-11-28 | 013 | 1 | the coder damaged files while editing and used git to restore them, against its rule C6; the result was correct and was accepted | coder habit | specs said "do not use git on files"; now guide "Never" 1 |
| 2026-11-28 | 013 | spec | the spec's `clean_library` fixture deleted every video, job and stored object in the application's own database and bucket | spec gap (the supervisor's) | task 019 moved tests to `moments_test` and `moments-test` with a guard; decision 19; briefing line above |
| 2026-11-28 | 016 | 1 | `backend/tests/clips.py` came back with one blank line between two functions and no final newline; the supervisor fixed two characters and accepted | coder habit | guide "Always" 4 and 5 |
| 2026-11-28 | 020 | 1 | the run ended after 34 seconds with the provider's error `ExceededBudget`; nothing changed, no report | environment (spending limit on the coder's key); not counted | asked the owner, who raised the limit |
| 2026-11-28 | 020 | 2 | BLOCKED, nothing changed: the model could not produce a call to its editing tool and sent about forty `echo` commands instead (9 cents, twice a normal run); the supervisor's review note had forbidden the shell, so it rightly stopped | capability (tool calling) made worse by a spec gap (the supervisor's review note) | guide "Always" 3 rewritten and a tested shell pattern added to the guide; review note corrected; fresh coder session for attempt 3 |
| 2026-11-28 | 024 | 1 | `backend/tests/test_documentation.py` (given complete) and the report came back without the final newline; the supervisor added it and accepted. The coder wrote through the shell and left out the `+ newline` part of the guide's pattern; its byte check did not look at the end of the file | coder habit, and a gap in the guide's check | the guide's byte check now also prints `end=True` |
| 2026-11-28 | 041 | dispatch | the first dispatch hung: the OpenCode CLI started but never created its session, printed nothing and was stopped at the 9 minute limit; nothing changed. The same command run again worked | environment (OpenCode client or service); not counted | the run log line says so. It happened again on 043: no request reached OpenCode's service after "cli starting". Cause: `opencode run` waits for standard input when it is not a terminal, and the supervisor's shell left it open. Start it with standard input from `/dev/null` (`< /dev/null` in bash); every run since has started at once |
| 2026-11-28 | 041 | 1 | accepted with two changes by the supervisor: the coder's code was right, but the spec's own test was flaky. Random pink noise in the fixture measured flatness 0.099 in one window against a threshold of 0.1, so the full suite failed once | spec gap (the supervisor's): a random fixture and a threshold with no margin | fixture seeded, threshold 0.05 (decision 28); for every threshold in a spec, measure the margin on both sides over several runs before writing it |

## Scorecard

One row per job, updated when the job closes.

| Job | Tasks | Accepted first try | After retry | Rewritten or split | Escalated | Done by supervisor |
|---|---|---|---|---|---|---|
| J001-foundation | 9 | 9 | 0 | 0 | 0 | 0 |
| J002-library | 19 | 18 | 1 (task 020, see below) | 0 | 0 | 0 |
| J003-clips | 11 | 11 | 0 | 0 | 0 | 0 |
| J004-moments | 16 | 16 | 0 | 0 (before any dispatch: 2 split, 2 merged into 1) | 0 | 0 |

Notes on J002: task 020 was dispatched three times. The first run was stopped by the spending limit on the coder's key and the second came back BLOCKED (the model could not call its editing tool, and the supervisor's note had forbidden the shell); neither is a retry in the framework's sense, and the third run passed. Three pieces of work were split before any dispatch, when the reference version showed they were too large: the upload API (013 and 014), the library page (022 and 027) and the last documentation task (026 and 028). In five tasks the supervisor touched the result during review: a final newline in 024, 025 and 028, two comment lines in 027, and in 020 its own slip in the guide. Coder time for the job: 3,455 seconds for 21 runs (1,504 for tasks 010 to 019, 1,951 for the 11 runs of the second session).

Notes on J003: 11 runs, 1,836 seconds of coder time (counted from `.coddy-agent/runs.jsonl`). Two pieces of work were split before any dispatch: the clip list and the video panel (036 and 039). The supervisor touched one result in review: a comment in task 035 that gave an untrue reason. Twice the supervisor's reference copy differed from the coder's file by one empty line where the coder had followed the spec and the reference had not (029, 031), and once by a final newline (037). The coder wrote through the guide's shell patterns in five of the eleven runs (029, 031, 034, 038, 039, by its own reports) because its editing tool did not respond; none of those runs failed. All the coder's acceptance commands were limited to the build and the test files of its task from 030 on.

Notes on J004: 16 tasks, 16 runs that did the work, 2,306 seconds of coder time, plus two dispatches that hung before the coder started (1,080 seconds, standard input left open; counted from `.coddy-agent/runs.jsonl`). Every task was accepted on its first attempt. Three changes to the plan were made before any dispatch: the two signal readers merged into 041; the moment list and its panel (051, 052) and the search and its place in the library (053, 054) split, each because five to seven files with long given content would not fit one nine-minute run. The supervisor touched three results in review: the spec's own flaky test in 041 (random noise, a threshold without margin), an untrue docstring sentence in 044, and an outdated phrase ("of a later task") in 041. In eight of the sixteen runs (041, 043, 045, 046, 048, 050, 052, 056, by their reports and final messages) the coder's file editing tool did not respond and it wrote through the guide's shell patterns; none of those runs failed. The heaviest run was 046 (the analysis job and its tests, 463 seconds), the lightest 055 (34 seconds).
