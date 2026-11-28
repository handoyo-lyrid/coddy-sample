## Attempt 1

Status: DONE

### Files changed
- compose.yaml: created (Postgres and RustFS services with healthchecks and persistent volumes; no `${...}` interpolation, no user name or password)
- .env.example: created (placeholder local values)
- .gitignore: created
- .gitattributes: created

### Commands run
- `docker compose config --quiet`: exit code 0, no output
- `docker compose up -d --wait`: exit code 0 (both containers started and became healthy)
- `docker compose ps --format "{{.Service}} {{.Health}}"`: printed `db healthy` and `storage healthy`, exit code 0
- `docker compose exec -T db psql -U moments -d moments -Atc "select 1"`: printed `1`, exit code 0
- `docker compose exec -T storage curl -fsS -o /dev/null http://127.0.0.1:9000/health/ready`: exit code 0
- `docker compose down`: exit code 0

### Notes
- All four files use LF line endings.
- The `$$` in the db healthcheck is intentional (prevents Compose interpolation so the variable is read inside the container).