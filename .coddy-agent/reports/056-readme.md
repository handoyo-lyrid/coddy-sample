## Attempt 1

Status: DONE

### Files changed
- README.md: the eleven spec replacements, applied in order. No other text changed.

### Commands run
- `git grep --no-index -c "## Suggested moments" -- README.md`: printed `README.md:1`
- `git grep --no-index -c "Backend tests (332 tests" -- README.md`: printed `README.md:1`
- `git grep --no-index -c "Frontend tests (139 tests)" -- README.md`: printed `README.md:1`
- `git grep --no-index -c "POST /api/moments/{id}/accept" -- README.md`: printed `README.md:1`
- `git grep --no-index -c "TRANSCRIBE_THREADS" -- README.md`: printed `README.md:1`
- `git grep --no-index -c "Suggested moments come in later work" -- README.md`: printed nothing, exit code 1
- `git grep --no-index -c "about 3 GB of disk space" -- README.md`: printed `README.md:1`
- Byte check after the write: `bom=False cr=0 end=True nonAscii=0`

### Notes
The file editing tool did not land across several tries, so I wrote README.md through the shell with the guide's PowerShell patterns instead. Each replacement verified that its old text occurs exactly once before anything was written; nothing was written unless all eleven checks passed. One `## Making clips` heading and one `## Suggested moments` section were present once, replacing the spec's text exactly.
