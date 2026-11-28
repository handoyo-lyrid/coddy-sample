## Attempt 1

Status: DONE

### Files changed
- frontend/src/videos.ts: created. The videos API client: the `VideoStatus` type, the `Video` and `VideoPage` interfaces, the `LIBRARY_PAGE_SIZE` and `MAX_PART_TRIES` constants, the `ApiError` class, the `listVideos` and `uploadVideo` functions, and the `formatDuration` and `formatSize` helpers. Helper functions (`errorFrom` for turning a failed answer into an `ApiError`, and `sendPart` for sending one part) are not exported. LF endings, no BOM.
- frontend/src/videos.test.ts: created. The exact test file from the spec. LF endings, no BOM.

### Commands run
- `docker compose build frontend-test`: exit code 0 (`Image moments-frontend-test Built`).
- `docker compose run --rm frontend-test`: exit code 0, output ends with `Tests  37 passed (37)`. Per-file lines: `src/health.test.ts (7 tests)`, `src/videos.test.ts (25 tests)`, `src/App.test.tsx (5 tests)`.
- `docker compose run --rm frontend-test npm run typecheck`: exit code 0 (`tsc --noEmit` completed with no output).
- `git grep --no-index -c "XMLHttpRequest" -- frontend/src/videos.ts`: prints nothing, exit code 1.
- Host check: `frontend/node_modules` and `frontend/dist` do not exist.

### Notes
- No dependencies were added; `frontend/package.json` and `frontend/package-lock.json` were not changed. `frontend/src/App.tsx`, `frontend/src/health.ts` and everything under `backend/` were left alone.
- The acceptance commands were run after the build, in the order the spec gives them.
