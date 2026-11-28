## Attempt 1

Status: DONE

### Files changed
- frontend/src/Library.tsx: the `search` prop, the `startAt` state, the `Search` component under the "Add videos" button, the `startAt` argument to `renderPanel`, and the key made of the video's id and the time so a jump to another time opens a fresh panel.
- frontend/src/Library.test.tsx: one new test at the end: opens the video a search found at the time the words are said, and from the start after Play.
- frontend/src/VideoPanel.tsx: the `startAt` prop and the `onLoadedMetadata` handler that sets the player's position once the video's length is known.
- frontend/src/VideoPanel.test.tsx: two new tests before the last one: the player starts at the time it was opened at once its length is known, and it is left at the start when it was not opened at a time.

### Commands run
- `docker compose build frontend-test`: exit code 0, image `moments-frontend-test` built.
- `docker compose run --rm frontend-test`: exit code 0, `Test Files 13 passed (13)` / `Tests 139 passed (139)`.
- `docker compose run --rm frontend-test npm run typecheck`: exit code 0, `tsc --noEmit` printed nothing.
- `docker compose build frontend`: exit code 0, image `moments-frontend` built.

### Notes
No review notes: first attempt. Files were written with the write tool (LF, no BOM, ASCII, one trailing newline), which left the files byte-identical in shape to the spec's given content.
