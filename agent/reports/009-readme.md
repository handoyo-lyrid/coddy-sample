## Attempt 1

Status: DONE

### Files changed
- `README.md`: new file. Markdown, LF line endings, no BOM, ASCII only, 143 lines (under the 200 line limit). Sections in the spec order: `# Moments`, `## Requirements`, `## Run it`, `## Services`, `## Health check`, `## Configuration`, `## Tests`, `## Dependencies`, `## Database migrations`, `## Layout`. Contains no default password or key values.

### Commands run
- `git grep --no-index -c "docker compose up -d --wait" -- README.md`: exit 0, prints `README.md:1`
- `git grep --no-index -c "docker compose run --rm backend pytest -q" -- README.md`: exit 0, prints `README.md:1`
- `git grep --no-index -c "docker compose run --rm frontend-test" -- README.md`: exit 0, prints `README.md:2`
- `git grep --no-index -c "http://127.0.0.1:8080/" -- README.md`: exit 0, prints `README.md:2`
- `git grep --no-index -c "docker compose run --rm backend-lock" -- README.md`: exit 0, prints `README.md:1`
- `git grep --no-index -c "S3_ENDPOINT_URL" -- README.md`: exit 0, prints `README.md:1`
- `git grep --no-index -c "moments-local-only" -- README.md`: exit 1, prints nothing (as required)

Verification of file format: no CR bytes, no non-ASCII bytes, no BOM, 143 lines.

### Notes
- No facts were added beyond the spec; the README uses exactly the commands, defaults and facts given in the spec.
