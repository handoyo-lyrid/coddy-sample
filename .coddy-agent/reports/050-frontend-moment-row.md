## Attempt 1

Status: DONE

### Files changed
- `frontend/src/MomentRow.tsx`: created; one candidate moment with its reason and the controls that fit its status (play, dismiss, restore, adjust start and end, save times, accept and export), with errors shown in a sentence.
- `frontend/src/styles.css`: added the `.moment*` rules at the end of the file, one blank line before the block.
- `frontend/src/MomentRow.test.tsx`: created; the 11 tests from the spec.

### Commands run
- `docker compose build frontend-test`: exit 0.
- `docker compose run --rm frontend-test`: exit 0; `Test Files 11 passed (11)`, `Tests 115 passed (115)`.
- `docker compose run --rm frontend-test npm run typecheck`: exit 0; `tsc --noEmit` with no output.
- `git grep --no-index -c "A candidate moment (MomentRow.tsx)" -- frontend/src/styles.css`: prints `frontend/src/styles.css:1`.

### Review notes addressed
None; this was attempt 1.

### Notes
None.
