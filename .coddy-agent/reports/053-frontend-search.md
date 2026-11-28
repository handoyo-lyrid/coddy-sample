## Attempt 1

Status: DONE

### Files changed
- frontend/src/Search.tsx: new. A search field over the transcripts with the best matches under it: the form (so Enter searches), the trimmed query, the failure sentence, the empty-result line, each match as one button (file name, time and words, opening its video at the moment the words are said), and the "Showing the best N of M matches." line when the search shows fewer than the total. Written exactly as the spec gives it.
- frontend/src/Search.test.tsx: new. The seven tests the spec gives, unchanged.
- frontend/src/styles.css: added the "Search over what was said (Search.tsx)" block at the end of the file, one empty line before it.

### Commands run
- `docker compose build frontend-test`: exit code 0.
- `docker compose run --rm frontend-test`: exit code 0; output contains `Test Files 13 passed (13)` and `Tests 136 passed (136)`.
- `docker compose run --rm frontend-test npm run typecheck`: exit code 0 (tsc --noEmit, no errors).
- `git grep --no-index -c "Search over what was said (Search.tsx)" -- frontend/src/styles.css`: prints `frontend/src/styles.css:1`.

### Notes
None. The two new files were written with LF line endings, no BOM and a single trailing newline (verified with a byte check: bom=False cr=0 end=True). The styles.css block was appended with the same conventions.
