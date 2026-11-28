## Attempt 1

Status: DONE

### Files changed
- frontend/src/MomentList.tsx (created): the candidate moments of one video - the state of its analysis, a bar over the timeline with a mark per non-dismissed moment, and one row per moment. Loads once at the start and polls every 3 seconds while the analysis is queued; the real listMoments and startAnalysis are the defaults for the props, so tests pass fakes.
- frontend/src/styles.css: added the "Candidate moments of a video (MomentList.tsx)" block at the end (the list, the bar, the marks, and the accepted-state colour).
- frontend/src/MomentList.test.tsx (created): copied exactly as the spec gives it - 11 tests.

### Commands run
- `docker compose build frontend-test`: exit code 0.
- `docker compose run --rm frontend-test`: exit code 0, output contains `126 passed` (`Test Files 12 passed (12)`, `Tests 126 passed (126)`).
- `docker compose run --rm frontend-test npm run typecheck`: exit code 0 (`tsc --noEmit` with no output).
- `git grep --no-index -c "Candidate moments of a video (MomentList.tsx)" -- frontend/src/styles.css`: prints `frontend/src/styles.css:1`.

### Notes
None. The bar marks use the same inline-style pattern as the clip editor's bar; dismissed moments stay in the list (with their Restore control) but are filtered out of the bar.
