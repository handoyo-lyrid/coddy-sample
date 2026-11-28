## Attempt 1

Status: DONE

### Files changed
- frontend/src/ClipList.tsx: new. The clips of one video: the ClipListProps interface with every field commented, POLL_MILLISECONDS, the errorMessage, detailsLine and stateText helpers, and the component with the refresh useCallback, the two effects (one to load, one to poll while any clip is processing), and the section, load-error line, loading and empty lines, and the clip list with title, details, state and download link per clip.
- frontend/src/ClipList.test.tsx: new. The exact content from the task spec (8 tests).
- frontend/src/styles.css: appended one empty line plus the clip-list block from the spec; no existing rules changed.

### Commands run
- `docker compose build frontend-test`: exit 0 (image moments-frontend-test built).
- `docker compose run --rm frontend-test`: exit 0; `Test Files 8 passed (8)`, `Tests 87 passed (87)`.
- `docker compose run --rm frontend-test npm run typecheck`: exit 0 (no output beyond the npm banner).
- `git grep --no-index -c "clip-title" -- frontend/src/styles.css`: printed `frontend/src/styles.css:1`, exit 0.

### Review notes addressed
None.

### Notes
The test file is copied from the spec character for character. No frontend/node_modules or frontend/dist was left on the host.
