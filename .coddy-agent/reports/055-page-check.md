## Attempt 1

Status: DONE

### Files changed
- e2e/check.mjs: replaced with the spec's version. The browser-problem collection moved into `openPage`, the Name field is an exact match, and a third walk (`walkThroughMoments`) covers the suggested moments and the search.
- compose.e2e.yaml: replaced with the spec's version. `e2e-clips` now also makes `moments.mp4` with `make_moments_clip`.

### Commands run
- `git grep --no-index -c "async function walkThroughMoments" -- e2e/check.mjs`: printed `e2e/check.mjs:1` (one match).
- `git grep --no-index -c "make_moments_clip(Path" -- compose.e2e.yaml`: printed `compose.e2e.yaml:1` (one match).
- `docker compose -p moments-e2e -f compose.yaml -f compose.e2e.yaml config --quiet`: exit code 0.

### Notes
The page check itself was not run, as the spec forbids. Both files verified LF line endings, no BOM, one final newline.
