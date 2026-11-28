## Attempt 1

Status: DONE

### Files changed
- frontend/src/VideoPanel.tsx: added the four moment props (listMoments, startAnalysis, updateMoment, acceptMoment), the playFrom function that moves the player to a position and plays, and the MomentList between the Close button and the editor; the file comment names the moments.
- frontend/src/VideoPanel.test.tsx: the fake API now fakes the moments API (listMoments, startAnalysis, updateMoment, acceptMoment) and the renderPanel helper passes all six fakes; three tests added at the end: the moments show between the player and the editor, clicking a bar moment starts playback at the moment's start, and accepting a moment reloads the clips list so its clip shows up.

### Commands run
- `docker compose build frontend-test`: exit code 0.
- `docker compose run --rm frontend-test`: exit code 0; output contains `Test Files 12 passed (12)` and `Tests 129 passed (129)`.
- `docker compose run --rm frontend-test npm run typecheck`: exit code 0 (tsc --noEmit, no errors).
- `docker compose build frontend`: exit code 0.

### Notes
None. The two files were written as given in the spec, character for character, with LF line endings, no BOM and a single trailing newline (verified with a byte check: bom=False cr=0 end=True).
