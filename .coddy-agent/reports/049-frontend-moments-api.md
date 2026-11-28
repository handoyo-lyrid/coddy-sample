## Attempt 1

Status: DONE

### Files changed
- frontend/src/moments.ts: created — the shapes the backend returns (analysis status, moment, video moments, search hit, search results) and one function per request: `listMoments`, `startAnalysis`, `updateMoment`, `acceptMoment`, `searchTranscripts`, plus `scoreOutOf100`.
- frontend/src/moments.test.ts: created — tests for the above, with a fake fetch that records its calls.

### Commands run
- `docker compose build frontend-test`: exit 0, `Image moments-frontend-test Built`.
- `docker compose run --rm frontend-test`: exit 0; output contains `Test Files  10 passed (10)` and `Tests  104 passed (104)`, including `src/moments.test.ts (12 tests)`.
- `docker compose run --rm frontend-test npm run typecheck`: exit 0, `tsc --noEmit` with no errors.

### Notes
Both files were copied character for character from the spec. Both end with one LF newline and carry no byte-order mark. The spec's test file names the `acceptMoment` answer with a `clip` containing only `id` and `name`; that is the shape the spec asks for and was left as given.
