## Attempt 1

Status: DONE

### Files changed
- `frontend/src/videos.ts`: one word — the helper is now `export async function errorFrom(...)`; nothing else in the file changed.
- `frontend/src/clips.ts`: created — the clips API client: `ClipStatus`, `Clip`, `ClipPage`, `NewClip`, `CLIP_PAGE_SIZE`, `listClips`, `createClip`, `clipDownloadUrl`, `formatPosition`, importing `errorFrom` from `./videos`.
- `frontend/src/clips.test.ts`: created — the tests the spec gives, copied character for character from the spec (verified against the spec byte for byte).

### Commands run
- `docker compose build frontend-test`: exit code 0 — `Image moments-frontend-test Built`.
- `docker compose run --rm frontend-test`: exit code 0, output contains `69 passed` — `Test Files 6 passed (6)`, `Tests 69 passed (69)` (16 new tests).
- `docker compose run --rm frontend-test npm run typecheck`: exit code 0, `tsc --noEmit` printed nothing.

### Notes
- Per the guide's fallback ("Editing tool does not work"), the files were written through the shell with the documented PowerShell pattern; line endings and the final newline were verified byte-wise after each write (`bom=False cr=0 end=True`). No `frontend/node_modules` or `frontend/dist` exist on the host. No other file was touched; `git status` shows only the three files above.
