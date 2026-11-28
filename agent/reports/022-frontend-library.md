## Attempt 1

Status: DONE

### Files changed
- frontend/src/Library.tsx: created. The library view: `POLL_MILLISECONDS`, the `LibraryProps` interface (not exported), the `UploadRow` interface, the `nextUploadKey` module-level counter, the `errorMessage`, `detailsLine` and `stateText` helpers, and the `Library` default export. `list` and `upload` default to `listVideos` and `uploadVideo`. Uploads run one file at a time; rows are updated with the function form of `setUploads`; a success removes the row and refreshes the list; a failure keeps the row with its reason. The list is re-asked every 3 seconds only while some video in `page.items` is `processing`. LF endings, no BOM.
- frontend/src/Library.test.tsx: created. The exact test file from the spec. LF endings, no BOM.
- frontend/src/styles.css: appended the Library view block after one empty line, after the existing rules, which were left alone. LF endings, no BOM.

### Commands run
- `docker compose build frontend-test`: exit code 0 (`Image moments-frontend-test Built`).
- `docker compose run --rm frontend-test`: exit code 0. Per-file lines: `src/health.test.ts (7 tests)`, `src/videos.test.ts (25 tests)`, `src/App.test.tsx (5 tests)`, `src/Library.test.tsx (12 tests)`; summary: `Test Files 4 passed (4)`, `Tests 49 passed (49)`.
- `docker compose run --rm frontend-test npm run typecheck`: exit code 0 (`tsc --noEmit` completed with no output).
- `git grep --no-index -c "video-list" -- frontend/src/styles.css`: prints `frontend/src/styles.css:4`, exit code 0.
- Host check: `frontend/node_modules` and `frontend/dist` do not exist.

### Notes
- No dependencies were added; `frontend/package.json` and `frontend/package-lock.json` were not changed. `frontend/src/App.tsx`, `frontend/src/videos.ts` and `frontend/src/main.tsx` were left alone.
- The acceptance commands were run after the build, in the order the spec gives them.
