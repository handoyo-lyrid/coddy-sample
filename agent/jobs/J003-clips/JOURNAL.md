# Journal: J003 Manual clips

Append-only. One entry per checkpoint.

## 2026-11-28T06:46Z  S-20261128-0643
- Did: session start. The framework moved from 0.4 (96b08e2) to 0.5 (0593b24) between sessions: read the changes (continuous mode in `SESSIONS.md` and `SETTINGS.md`, the checkpoint skill's task-limit step, compaction notes), ran `init-project.ps1` (skills refreshed), added the template's "Compact Instructions" section to `AGENTS.md`. `machine.json` now has `continuous: true`. No `STOP`; the last session ended cleanly with `BLOCKED` for the owner's review. The owner then said in conversation: "make the updates for the directive changes. merge job/J002-library. then move on to job 3." Wrote the three changes proposed in the J002 job file into the project directive (RustFS in the text, nginx in the image grant, a grant for a headless browser image limited to the app's own pages) and changed its `Updated` line; committed that on `job/J002-library` (c62064b) and fast-forwarded `main` to it. Nothing was pushed. Created `job/J003-clips` from `main` and opened this job. Decided and recorded the design before the first spec, as the directive asks: decisions 23 (data model), 24 (API), 25 (export) and 26 (the page). Planned ten tasks, 029 to 038.
- Learned: editing a directive is normally not an agent's to do (`DIRECTIVES.md`); here the owner ordered it directly, which outranks the rule file, and the `Updated` line says who wrote the change in. Continuous mode means this session rolls over at ten accepted tasks instead of stopping.
- Next: task 029: try the `clips` table and model in a scratch copy, then write the spec.

## 2026-11-28T06:52Z  S-20261128-0643
- Did: wrote a reference `Clip` model, migration 0003, a test file and the one change the tests' cleanup needs (delete clips before videos) in a scratch copy under the Compose project `momentsref`: 141 backend tests pass (130 old, 11 new), and the existing test that compares the models with the migrated database agrees. Wrote the spec for task 029 with the model class, the migration and the test file given complete.
- Learned: the foreign key from clips to videos makes the database refuse to delete a video that has clips, which fits the rule that originals are never deleted; a test states it. The cleanup between tests has to delete clips first.
- Next: dispatch task 029-clip-model attempt 1.
