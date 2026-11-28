## Attempt 1

Status: DONE

### Files changed
- frontend/src/ClipEditor.tsx: new. The clip editor: five useState values, toMark and problemWith helpers, and the bar, range line, two mark fields with Set buttons, name field, Export button, hint and error line.
- frontend/src/ClipEditor.test.tsx: new. The exact content from the task spec (10 tests).
- frontend/src/styles.css: appended one empty line plus the clip-editor block from the spec; no existing rules changed.

### Commands run
- `docker compose build frontend-test`: exit 0 (image moments-frontend-test built).
- `docker compose run --rm frontend-test`: exit 0; `Test Files 7 passed (7)`, `Tests 79 passed (79)`.
- `docker compose run --rm frontend-test npm run typecheck`: exit 0 (no output beyond the npm banner).
- `git grep --no-index -c "clip-bar-range" -- frontend/src/styles.css`: printed `frontend/src/styles.css:1`, exit 0.

### Review notes addressed
None.

### Notes
The test file is copied from the spec character for character. The only inline style in the app is the one on clip-bar-range, as the spec allows. No frontend/node_modules or frontend/dist was left on the host.
