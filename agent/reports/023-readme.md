## Attempt 1

Status: DONE

### Files changed
- README.md: rewrote the introduction's current-state paragraph, added the image-size line to Requirements, updated the Run it section (five services, new rebuild line, new page-views paragraph), added a new "Using the library" section, added the `worker` service row and the `docker compose logs worker` command, added a new "API" section, added the `UPLOAD_PART_SIZE_BYTES` row to Configuration, rewrote the Tests section text and rebuild command, and changed the `app/` line in the Layout tree. Sections not named in the spec (Health check, Dependencies, Database migrations) are unchanged.

### Commands run
- `git grep --no-index -c "docker compose logs worker" -- README.md`: `README.md:1`, exit 0
- `git grep --no-index -c "docker compose build backend worker frontend frontend-test" -- README.md`: `README.md:1`, exit 0
- `git grep --no-index -c "docker compose up -d --build --wait" -- README.md`: `README.md:1`, exit 0
- `git grep --no-index -c "moments_test" -- README.md`: `README.md:1`, exit 0
- `git grep --no-index -c "UPLOAD_PART_SIZE_BYTES" -- README.md`: `README.md:1`, exit 0
- `git grep --no-index -c "/api/videos/{id}/preview" -- README.md`: `README.md:1`, exit 0
- `git grep --no-index -c "Add videos" -- README.md`: `README.md:1`, exit 0
- `git grep --no-index -c "moments-local-only" -- README.md`: nothing printed, exit 1
- `git grep --no-index -c "all four services" -- README.md`: nothing printed, exit 1

File check: no byte-order mark, no carriage returns, ends with a newline, ASCII only, 198 lines (under 260).

### Review notes addressed
None (attempt 1).

### Notes
- No secrets were copied into the README; the Configuration table keeps the "set in `.env.example`" wording for the credential rows, as the spec requires not to paste any values from `.env.example`.
