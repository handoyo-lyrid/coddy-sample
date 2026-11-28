# J004 journal

## 2026-11-28T15:20Z  S-20261128-1457
- Did: session start. Launch prompt: supervisor, profile `supervisor-default`, effort high, and the owner's order "Run the next job override the default model for this job to Opus 5.5 and effort High", read as the supervisor's model and effort for job 4 (the job's `supervisorEffort: xhigh` had already been removed from `settings.json` by the owner, uncommitted). No `STOP`. `STATUS.md` said IDLE. The framework moved to 0.6 (efab7d0); the folder move from `agent/` to `.coddy-agent/` had been staged by the setup script and the setup assistant. Created `job/J004-moments` from `main` (7f60643) and committed, each by itself: the move (ad47821), the owner's settings edit (24c2fc4), the path corrections in `AGENTS.md` and the README (a7b3f95). Ran `setup/init-project.ps1`: skills refreshed to efab7d0. Opened the job; wrote decisions 28 to 33.
- Tried in scratch, with throwaway containers from the backend image (the owner's five services untouched): faster-whisper 1.2.1 (ctranslate2 4.9.1, onnxruntime 1.32.0, av 19.0.2, numpy 2.5.5 install on Python 3.13); its own file decoding fails with PyAV 19, arrays work; `tiny`, `base`, `small` all transcribe a generated flite sentence correctly, 4, 8 and 25 seconds for 5 seconds of speech; with the activity filter on, tone and noise give no text. Debian's ffmpeg has `flite`, `scdet` and `ebur128`. On a generated 30 second fixture, half-second windows of 16 kHz mono separate silence (-54 dB), speech, a loud tone and pink noise by level, and pink noise from speech and tones by spectral flatness (0.13 to 0.19 against at most 0.008); `scdet` finds both cuts at 10 and 20 seconds with scores 28.6 and 27.5. Audio pass 0.4 seconds, scene pass 1.3 seconds for 30 seconds of video.
- Learned: a five minute video will take about 75 seconds to transcribe with `base` on 4 threads.
- Next: reference version of task 040 (the tables) in a scratch clone, then its spec.

### Framework feedback
- The owner's order named a model that no profile in `machine.json` has (`supervisor-default` is `claude-fable-5-2`). `SETTINGS.md` says a human speaking directly outranks every level and G18 says use only profiles; the session follows the human and records the model under the profile name it was launched with. A line in `SETTINGS.md` on how to record a human's direct model override would remove the doubt.
- Writing files from the supervisor's Bash tool with a quoted heredoc failed once on a long text with backticks and quotes ("unexpected EOF while looking for matching"); nothing was written. The file tool is the safer way for long records.

## 2026-11-28T15:45Z  S-20261128-1457
- Did: reference version of task 040 in the scratch clone (Compose project `momentsref`, ports 18000 and 18080): migration 0004, models `Moment` and `TranscriptSegment`, the three video columns, the cleanup, 20 new tests. The comparison of models and database passes with the generated `tsvector` column and the GIN index; full backend suite 232 passed in 162 seconds. Wrote the spec for task 040 with every file given complete (filled from the reference copy by a scratch helper).
- Next: dispatch task 040-moments-model attempt 1.

## 2026-11-28T16:05Z  S-20261128-1457
- Did: dispatched task 040 attempt 1 (coder-default, session ses_coddy040momentsmodel, 59 seconds, exit 0). Report: DONE. Reviewed: only the four named files, the report and the run log changed; all four files are byte for byte the reference copy's (no byte-order mark, no carriage return, ASCII, one final newline). Reran: build exit 0; the four model and migration test files 43 passed; full backend suite 232 passed in 220 seconds. Accepted task 040.
- Learned: the analysis can decode the sound once to a raw file that both the level reader and the speech recogniser read (decision 28 corrected: a file rather than a pipe, so `run_ffmpeg` and its time limit are reused). Reference of task 041 (`backend/app/signals.py`, numpy, a generated 30 second fixture with speech, a loud tone, pink noise and two cuts): 13 tests pass at the first run.
- Next: merge 040, write and dispatch the spec for task 041.

## 2026-11-28T16:15Z  S-20261128-1457
- Did: merged task 040 into the job branch (ba3b904). Merged the planned tasks 041 and 042 into one, 041-signals (both readers, about 100 lines, five files), and wrote its spec: the module described by behaviour with its constants, dataclasses and docstring given exactly; the test file and the fixture helper given complete; numpy through the lock helper. In the reference copy the spec's test command gives 31 passed.
- Next: dispatch task 041-signals attempt 1.

## 2026-11-28T16:50Z  S-20261128-1457
- Did: the first dispatch of task 041 hung: the OpenCode CLI started (its log has "cli starting") but never created the session and printed nothing; stopped at 540 seconds; nothing changed; logged in `runs.jsonl` with a note and not counted. Dispatched again: attempt 1 (session ses_coddy041signals, 170 seconds, exit 0), report DONE. Reviewed: only the five named files, the report and the run log changed; the lock file, `requirements.in`, the fixture helper and the test file equal the reference copy; `signals.py` follows the spec with its own docstring wording and an equivalent parser. Changed one docstring phrase myself ("of a later task"). Reran: lock helper exit 0 with no further change, numpy pinned once, build exit 0, 31 passed. Full suite: 245 passed and 1 failed, `test_crowd_noise_is_noise_like_and_the_loud_tone_and_speech_are_not`: one window of the random pink noise had flatness 0.099 against the spec's 0.1. The spec's fault, not the coder's. Fixed in the fixture (`seed=7`) and the test (above 0.05 for crowd, below 0.02 for speech and tone); five runs now give crowd 0.134 to 0.205 and the rest at most 0.0018; decision 28 updated to 0.05. Rebuilt, 31 passed. Accepted task 041.
- Learned: every threshold in a spec needs its margin measured over several runs, and a generated fixture must be deterministic. Recorded in the coaching notes.
- Next: merge 041; spec 043 (speech) from the reference copy, where faster-whisper, `av<19` and the model baked into the image at its revision pass 25 tests (the image grows from 1.0 to 1.8 GB; the build took 4 minutes).

## 2026-11-28T17:05Z  S-20261128-1457
- Did: merged task 041 into the job branch (63b6083). Wrote the spec for task 043 (speech): dependencies through the lock helper, the Dockerfile given complete (the model download at its revision, `HF_HUB_OFFLINE=1`), two settings, the module described by behaviour with its docstrings and constants given, the test file given complete. In the reference copy the spec's test command gives 25 passed in 46 seconds; the image holds the model in `/opt/whisper/base`.
- Next: dispatch task 043-speech attempt 1.

## 2026-11-28T17:45Z  S-20261128-1457
- Did: the first dispatch of task 043 hung like the first one of 041 (no request reached OpenCode's service after "cli starting"; stopped at 540 seconds; logged with a note, not counted). Hypothesis: `opencode run` waits for standard input when it is not a terminal. Changed the dispatch helper to give it `/dev/null`; the next dispatch started at once: attempt 1 (session ses_coddy043speech, 313 seconds, exit 0), report DONE; the coder's editing tool did not respond and it wrote through the guide's shell pattern, byte-checked. Reviewed: only the six named files, the report and the run log changed; lock file, Dockerfile, config and test file equal the reference; `speech.py` follows the spec (its own docstrings, a list per chunk instead of a flag, same behaviour). Reran: lock helper exit 0, the two pins found once each, build exit 0, 25 passed. Full suite 253 passed in 319 seconds. Accepted task 043.
- Learned: the hang is the coder tool's client waiting on standard input, not the model or the service (recorded in the coaching notes). The backend suite now takes over five minutes: the speech tests load the model and transcribe.
- Next: merge 043; dispatch 044 (spec written from the reference: 35 passed there); 045 is written too.

## 2026-11-28T17:55Z  S-20261128-1457
- Did: dispatched task 044 attempt 1 (session ses_coddy044momentevents, 120 seconds, exit 0; started at once with standard input closed). Report: DONE. Reviewed: only `moments.py`, its test file, the report and the run log; the test file equals the reference; the module follows the spec, with its own docstrings and lists instead of tuples while a run is built. One docstring claimed that the order of events decides the order in a reason, which is untrue (strength does); corrected that sentence myself. Reran: build exit 0, 35 passed. The module is pure, so the full suite runs after 045. Accepted task 044.
- Next: merge 044; dispatch 045 (spec copied from scratch, 52 passed in the reference).

## 2026-11-28T18:05Z  S-20261128-1457
- Did: dispatched task 045 attempt 1 (session ses_coddy045momentcandidates, 131 seconds, exit 0), report DONE; the coder appended through the shell because its editing tool did not respond. Reviewed: only additions at the end of `moments.py`, the test file (equal to the reference), the report and the run log; the six functions follow the spec step by step, docstrings true. Reran: build exit 0, 52 passed; full backend suite 286 passed in 263 seconds. Accepted task 045.
- Next: merge 045; reference and spec for task 046, the analysis job.

## 2026-11-28T18:35Z  S-20261128-1457
- Did: merged task 045 into the job branch (e838c90). Reference of task 046 in the scratch copy: `analyse_video` and its failure handler in `processing.py`, queued by `process_video` in the same transaction; two existing tests adapted (the job list after processing; the export tests' helper removes the queued analysis); seven new tests, among them the job's "Done when" for the known loud segment and for one failure not blocking another video. 41 passed at the first run. On the generated fixture the analysis proposes three candidates: 1.8 to 7.0 (speech, also loud against the quiet tone), 9.0 to 17.0 (the loud tone with the cut at 10), 19.0 to 25.0 (loud, crowd-like, the cut at 20); all three score 1.0 because a loud run of 20 dB or more above the median has full strength.
- Learned: the loud strength saturates on generated sound; on real footage the spread will be smaller. Worth looking at with the owner's videos at the end of the job.
- Next: dispatch task 046-analyse-job attempt 1.

## 2026-11-28T19:15Z  S-20261128-1457
- Did: dispatched task 046 attempt 1 (session ses_coddy046analysejob, 463 seconds, exit 0), report DONE; the coder's editing tool did not respond and it wrote through the guide's shell patterns. Reviewed: only the four named files, the report and the run log changed; all four are byte for byte the reference copy's, `processing.py` included. Reran: build exit 0, 41 passed; full backend suite 293 passed in 335 seconds. Accepted task 046. The first two "Done when" items of the job are now automated tests: `test_the_known_loud_segment_of_a_generated_video_becomes_a_candidate` and `test_analysis_of_one_video_can_fail_without_blocking_the_others`.
- Meanwhile, references in the scratch copy: task 047 (moments API, 85 passed), task 048 (search, 36 passed), task 049 (frontend client, 104 frontend tests, type check clean). All three passed at the first run.
- Next: merge 046; dispatch 047.

## 2026-11-28T17:04Z  S-20261128-1457
- Correction: the times in the headings of the entries above from "16:15Z" on were written from an estimate, not read from a clock, and run ahead of the real time (the entry headed 19:15Z was written at about 16:53Z). The commit times are the record: spec 041 15:29Z, accepted 15:52Z; spec 043 15:57Z, accepted 16:19Z; 044 16:19Z to 16:22Z; 045 16:22Z to 16:30Z; 046 16:35Z to 16:52Z; spec 047 16:52Z. From this entry on every heading comes from `date -u`.
- Did: dispatched task 047 attempt 1 (session ses_coddy047momentsapi, 263 seconds, exit 0), report DONE. Reviewed: only the six named files, the report and the run log changed; `clips.py`, `main.py`, both test files equal the reference; `schemas.py` equals it; `moment_routes.py` follows the spec with its own docstrings, all true. Reran: build exit 0, 85 passed; full backend suite 317 passed in 370 seconds. Accepted task 047. The job's "dismissing survives a restart" has its automated test (`test_dismissing_a_moment_is_saved_and_survives_a_restart`, which closes every database connection between the two requests); the restart of real containers is checked at the end of the job.
- Meanwhile, references in the scratch copy for tasks 050 (`MomentRow`, 115 frontend tests) and 051 (`MomentList` and the panel, 129 frontend tests, type check clean).
- Learned: a third time in this project a number in a record came from memory instead of a command, this time the clock. The checkpoint now takes its time from `date -u`.
- Next: merge 047; dispatch 048 (search).

## 2026-11-28T17:07Z  S-20261128-1457
- Did: dispatched task 048 attempt 1 (session ses_coddy048searchapi, 113 seconds, exit 0), report DONE. Reviewed: only the four named files, the report and the run log; `schemas.py`, `main.py` and the test file equal the reference; `search.py` follows the spec (its own docstring wording, rows fetched before the list is built). Reran: build exit 0, 36 passed. Accepted task 048; the full backend suite runs in the background on the job branch while task 049 (frontend only) runs, and its result goes in the next entry. The backend of the job is complete.
- Next: merge 048; dispatch 049.

## 2026-11-28T17:09Z  S-20261128-1457
- Did: dispatched task 049 attempt 1 (session ses_coddy049frontendmomentsapi, 81 seconds, exit 0), report DONE. Reviewed: only the two named files, the report and the run log; both are byte for byte the reference. Reran: build exit 0, 104 frontend tests passed, type check exit 0. Accepted task 049.
- Next: merge 049; dispatch 050 (`MomentRow`).

## 2026-11-28T17:12Z  S-20261128-1457
- Did: dispatched task 050 attempt 1 (session ses_coddy050frontendmomentrow, 125 seconds, exit 0), report DONE; the style block was appended through the guide's shell pattern. Reviewed: only the three named files, the report and the run log; the test file and the stylesheet equal the reference; `MomentRow.tsx` has the given props and markup, its own comment wording, and `run` as a function declaration; the handlers follow the spec. Reran: build exit 0, 115 frontend tests passed, type check without errors, the style block found once. Accepted task 050. Planned tasks 050 and 051 were renamed to match how the work was split: the row, then the list with its bar and its place in the panel.
- Next: merge 050. Ten tasks accepted in this session: roll over (continuous mode) after the result of the full backend suite for 048 is in.

## 2026-11-28T17:15Z  S-20261128-1457
- Did: the full backend suite on the job branch with 048 merged: 332 passed in 418 seconds. Wrote the spec of task 051 and split it before any dispatch: five files with three long ones were too much for one nine-minute run, so the list (051) and its place in the panel (052) are two tasks; search becomes 053, the page check 054, the README 055. Both specs are committed. In the reference, the bar's marks needed a two-class selector, because `.player button` gives every button in the panel a top margin.
- Rollover: this session has accepted ten tasks (040, 041, 043, 044, 045, 046, 047, 048, 049, 050), the limit in `machine.json`, and `continuous` is on. Safe point: no coder running, tree clean, the owner's services untouched; the reference copy `momentsref` keeps running in scratch for the successor.
- Learned: ten tasks in this session, every one accepted on its first attempt; two dispatches hung before the coder started (standard input), two results got a small fix from the supervisor (041: the spec's flaky test; 044: an untrue docstring sentence).
- Next: a new session starts in place: reread both directives, the status file, the job file, the next-step note, the coder guide and the coaching notes from disk, then dispatch 051.

## 2026-11-28T17:15Z  S-20261128-1715
- Did: session start after the rollover: no `STOP`; reread from disk the main directive and the project directive (both unchanged, `Updated` 2026-11-28), `settings.json` (unchanged), the status file, the job file, the next-step note, the coder guide and the coaching notes; framework still 0.6 (efab7d0), skills current; tree clean on `job/J004-moments` at bf49fe6, no lock. The context could not be compacted on request, so this session still remembers the last one; what it does next is what the next-step note says.
- Next: dispatch task 051-frontend-moment-list attempt 1.

## 2026-11-28T17:18Z  S-20261128-1715
- Did: dispatched task 051 attempt 1 (session ses_coddy051frontendmomentlist, 101 seconds, exit 0), report DONE. Reviewed: only the three named files, the report and the run log; the test file and the stylesheet equal the reference; `MomentList.tsx` has the given props and markup, its own comment wording, and the same behaviour. Reran: build exit 0, 126 frontend tests passed, type check without errors, the style block found once. Accepted task 051.
- Next: merge 051; dispatch 052 (the panel).

## 2026-11-28T17:19Z  S-20261128-1715
- Did: dispatched task 052 attempt 1 (session ses_coddy052frontendpanelmoments, 63 seconds, exit 0), report DONE. Reviewed: only the two named files, the report and the run log; both byte for byte the reference. Reran: build exit 0, 129 frontend tests passed, type check without errors, `docker compose build frontend` exit 0. Accepted task 052. The moments are now in the page.
- Next: merge 052; reference and spec for 053 (search in the library).

## 2026-11-28T17:21Z  S-20261128-1715
- Did: merged task 052 (e02bd25). Search in the library needs seven files (the component, its test, the styles, the library and its test, the panel and its test), so it was split before any spec: 053 the search component, 054 its place in the library and the panel opening at the time found; the page check becomes 055 and the README 056 (17 tasks in the job, one of them dropped, within the directive's 20). Reference of 053 in the scratch copy: 136 frontend tests, type check clean. Spec written from it.
- Next: dispatch task 053-frontend-search attempt 1.

## 2026-11-28T17:23Z  S-20261128-1715
- Did: dispatched task 053 attempt 1 (session ses_coddy053frontendsearch, 76 seconds, exit 0), report DONE. Reviewed: only the three named files, the report and the run log; the test file and the stylesheet equal the reference; `Search.tsx` has the given props and markup, its own comment wording. Reran: build exit 0, 136 frontend tests passed, type check without errors, the style block found once. Accepted task 053.
- Next: merge 053; reference and spec for 054.

## 2026-11-28T17:25Z  S-20261128-1715
- Did: merged task 053 (74618b6). Reference of task 054 in the scratch copy (the search in the library, the panel's `startAt`): 139 frontend tests, type check clean, the served page builds. Spec written with the four files given whole: the changes are many small ones spread over each file.
- Next: dispatch task 054-frontend-library-search attempt 1.

## 2026-11-28T17:27Z  S-20261128-1715
- Did: dispatched task 054 attempt 1 (session ses_coddy054frontendlibrarysearch, 95 seconds, exit 0), report DONE. Reviewed: only the four named files, the report and the run log; all four byte for byte the reference. Reran: build exit 0, 139 frontend tests passed, type check without errors, `docker compose build frontend` exit 0. Accepted task 054. Every feature of the job is now in the code; what remains is the page check, the README and the final check.
- Next: merge 054; try the whole job in a real browser against the scratch copy, then the spec for 055.

## 2026-11-28T17:31Z  S-20261128-1715
- Did: merged task 054 (169022e). Reset the scratch copy to the job branch and extended the page check there: a third walk in Chromium with the generated moments video. Ran it against a throwaway copy (`-p moments-e2e`): `PAGE CHECK PASSED` in 106 seconds. Moments found: 0:01.8 to 0:07.0, 0:09.0 to 0:17.0, 0:19.0 to 0:25.0; the bar's first mark moved the player to 2.3 (moment start 1.8); the dismissal was still there after a reload; the accepted moment was exported and downloadable; the search for "dolphins" opened the video at 0:02.8. Read the screenshots at desktop and at phone width: the bar shows one mark per moment, an accepted one green, a dismissed one off the bar and faded in the list; nothing overlaps. Removed the copy with `down -v` (no container or volume of `moments-e2e` left; the owner's five services running). Spec 055 gives both files complete.
- Learned: every candidate of the generated video scores 100, because its loud parts are 30 dB above a near-silent median; the ranking only orders them by start. On real footage the spread is smaller; to be looked at with the owner's videos.
- Next: dispatch task 055-page-check attempt 1.

## 2026-11-28T17:33Z  S-20261128-1715
- Did: dispatched task 055 attempt 1 (session ses_coddy055pagecheck, 34 seconds, exit 0), report DONE. Reviewed: only the two named files, the report and the run log; both byte for byte the reference. Reran the three acceptance commands (as expected) and the page check itself from the project folder: `PAGE CHECK PASSED`, same three moments, the search opened the video at 2.8; removed its copy with `down -v`, nothing of `moments-e2e` left. Accepted task 055.
- Next: merge 055; the README (056).

## 2026-11-28T17:34Z  S-20261128-1715
- Did: merged task 055 (2a0f8af). Wrote the README changes in the scratch copy (a new section "Suggested moments" with the search, the five new routes, the two settings, the counts 332 and 139, the image size 1.8 GB from `docker images`, the longer page check) and the spec for task 056 with the eleven replacements given exactly.
- Next: dispatch task 056-readme attempt 1.

## 2026-11-28T17:36Z  S-20261128-1715
- Did: dispatched task 056 attempt 1 (session ses_coddy056readme, 99 seconds, exit 0), report DONE; written through the guide's shell patterns. Reviewed: only `README.md`, the report and the run log; the README is byte for byte the reference (ASCII, LF, one final newline). Reran the seven checks: as expected. Accepted task 056. All 16 tasks of the job are accepted.
- Next: merge 056; project facts in `AGENTS.md`, the scorecard; then the final check from a fresh clone.

## 2026-11-28T17:37Z  S-20261128-1715
- Did: merged task 056 (7e13d18). Brought the project facts in `AGENTS.md` up to date (what the app does after job 4, faster-whisper and its model in the image, the test counts and times, the new modules, 33 decisions). Added the job's row and notes to the scorecard in `.coddy-agent/COACHING.md`; the figures come from `.coddy-agent/runs.jsonl` (16 working runs, 2,306 seconds; two hung dispatches, 1,080 seconds) and the reports (eight runs wrote through the shell). A first draft of the notes said "eleven" and "four" from memory; corrected from the files before committing.
- Next: the final check from a fresh clone.

## 2026-11-28T17:53Z  S-20261128-1715
- Did: verified the job from a fresh clone of the branch (1bb3c36): all four images built without cache in six minutes under the Compose project `momentsverify` (ports 18000 and 18080); `up -d --wait` exit 0, five services, health 200 through both ports; by request in that copy the generated moments video was processed and analysed in 18 seconds, its second moment dismissed, backend and worker restarted with `docker compose restart`, and the dismissal read back after the restart; the search found "dolphins" at 2.8 seconds; `pytest -q` 332 passed in 282 seconds; frontend 139 passed; type check exit 0; page check from the clone `PAGE CHECK PASSED`. Removed the verify copy, the page check's copy and the reference copy with their volumes and images; the owner's five services untouched. Closed the job: `Status: DONE` and the outcome in `JOB.md`. Added two lessons about the coder to the machine's lessons file (standard input; size per run).
- Learned: job 4 took 16 tasks and 16 working coder runs (2,306 seconds), every task accepted on its first attempt, in two sessions (one rollover). The analysis works end to end on generated footage; on real footage it has not been seen yet.
- Next: the owner reviews branch `job/J004-moments`. Job 5 starts only when the owner says so, and begins by asking for the model endpoint.

### Framework feedback
- The rollover in place gave a new session ID and a reread from disk, but not a fresh context (the tool cannot compact on request), as noted in job 3. The launcher would give one.
- Twice the coder tool's client hung before starting because its standard input was left open by the supervisor's shell. The `coddy-opencode` skill's coder run command could add `< /dev/null` (or its PowerShell equivalent) to the command line it gives.
- The checkpoint skill could say that every time in a record is read from a clock; the first session of this job wrote estimated times into all eleven of its headings, eight of them ahead of the real time, before noticing; the correction is in the journal entry of 17:04Z.
- A split decided before dispatch changes the task numbers of the rest of the job; the framework does not say whether a split task keeps its ID with a letter or takes the next free number. This job took the next free numbers and recorded each split in `JOB.md`.

## 2026-11-28T18:18Z  S-20261128-1810
- Context: after the job closed, the owner asked whether moments can also be found by how much movement there is, and then ordered a measurement on their two videos first. Not a task of the job; nothing in the code changed.
- Did: a scratch script in a throwaway container from the backend image on the app's network, read only (SELECT on `videos`, GET on the two previews). Per pair of frames (320 pixels wide, 10 per second, grey): the plain frame difference, the shift of the whole picture by phase correlation, and the difference left after taking that shift out. Printed numbers and times only; no frame, file name or words of the owner's videos entered the supervisor's context (project privacy rule). Thumbnails at the spans found were written to the session scratch folder for the owner to look at; the supervisor did not open them. A first run clamped the compensation at 16 pixels while the camera moved up to 47; corrected and run again.
- Measured: video A (25 s): camera moving 30 % of the time; the plain difference finds three spans above twice its median (6.6, 9.1, 11.6 s), the compensated measure none, so those were camera moves. Video B (301 s): camera moving 88 % of the time, median shift 5.5 pixels per tenth of a second; the compensated measure still follows the camera (correlation 0.44; 0.78 in video A), because a hand-held phone also rotates, tilts and zooms, which a shift does not remove. Spans above twice the median: only in the last 30 seconds (291.6 to 293.1 and 294.6 to 296.6 s compensated; six spans from 273 s plain). The motion pass costs 36 s for 301 s of video.
- Learned: the job 4 analysis on real footage: video A two candidates (scores 0.78 and 0.40), video B eleven (0.61 down to 0.20; four loud, six speech, one scene); analysis took 64 s for 301 s, about a fifth of the length. The scores spread on real footage, unlike on the generated video.
- Next: the owner looks at the report page and decides; open questions in the status file.

## 2026-11-28T18:55Z  S-20261128-1810
- Did: check-in on the owner's order ("let's check-in what we have right now; I may continue this on another Coddy machine"). Moved the movement measurement script from scratch into this job folder (`measure_motion.py`, with how to run it and the warning that its output must never be committed); updated `NEXT.md` for a successor on another machine (the push, the supervisor setting of this job, the open movement question). Committed, and pushed `job/J004-moments` to `origin`: pushing is not granted by the directives, the owner ordered it directly. `main` untouched.

## 2026-11-28T20:30Z  S-20261128-2030
- Did: merged `job/J004-moments` into `main` on the owner's order ("you can merge it to main"). Merging is not granted by the directives; the owner ordered it directly. Fast-forward: `main` moved from 7f60643 (jobs 1 to 3) to the tip of the job branch, which includes this entry.
- Next: the owner decides whether `main` is pushed, whether to rebuild the running copy, the movement question, and job 5.
