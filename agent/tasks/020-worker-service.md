# 020: Worker service

## Goal
The background worker runs as its own service, `worker`, in Docker Compose. Until now the worker code exists (`backend/app/worker.py`) but no container runs it, so an uploaded video stays in the state `processing` for ever. After this task `docker compose up -d --wait` starts five services, and uploaded videos get their thumbnail and preview.

## Context
- The worker uses the same image as the backend and only a different command: `python -m app.worker`. It needs the same configuration (database and object storage), so it loads the same two env files.
- The backend applies the database migrations and creates the storage bucket when it starts. The worker must not start before that, which is why it waits for the backend to be healthy.
- Nothing connects to the worker. It publishes no port and has no healthcheck.
- You change one file and write no code.

## Files

### Change `compose.yaml`
Add the block below under `services:`, after the `backend` service and before the `frontend` service. Keep one empty line before it and one after it, like between the other services. Indent it like the other services (two spaces before `worker:`). Copy it exactly, comment lines included. Do not change any other service or the `volumes:` section.

```yaml
  # Runs the queued background jobs, such as turning an uploaded video into a thumbnail and a preview.
  # Same image as the backend, different command. It waits for a healthy backend because the backend
  # applies the database migrations and creates the storage bucket when it starts.
  # Nothing connects to it, so it publishes no port and has no healthcheck.
  worker:
    build: ./backend
    command: ["python", "-m", "app.worker"]
    env_file:
      - .env.example
      - path: .env
        required: false
    depends_on:
      backend:
        condition: service_healthy
```

## Constraints
- Do not create or change any file other than `compose.yaml` and your report. In particular do not change anything under `backend/` or `frontend/`.
- No new images and no new dependencies.
- Do not add `ports`, `healthcheck`, `restart`, `volumes` or `environment` to the new service.

## Settings
- runMinutes: 9
- reason: this machine has no dispatcher, so the supervisor starts the coder in the foreground, and its tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order. Other containers of this project are already running; that is expected.

- `docker compose config --quiet`: prints nothing, exit code 0.
- `docker compose build worker`: exit code 0. (Before this task it fails with `no such service: worker`.)
- `docker compose up -d --wait`: exit code 0.
- `docker compose ps --format "{{.Service}} {{.State}}"`: prints exactly five lines, in any order: `backend running`, `db running`, `frontend running`, `storage running` and `worker running`.
- `docker compose build backend`: exit code 0.
- `docker compose run --rm backend pytest -q`: exit code 0, and the last line of the output contains `114 passed`. The tests use their own database and bucket, so the running worker does not disturb them.

## Review notes (after attempt 1)
- Attempt 1 ended before anything was changed, for a reason outside the task: the model provider refused further requests. Nothing is wrong with the spec and nothing has been done yet. Start from the beginning.
- Required change: make the one edit to `compose.yaml` with your file editing tool. Do not run `python` on the host to edit the file (coder guide, "Always" 1 and 3). If your editing tool fails, write a BLOCKED report that says so; do not keep trying shell commands.

## Review notes (after attempt 2)
- Your BLOCKED report was the right thing to do with the note above. The note was wrong: it took the shell away from you. This note replaces it.
- Required change: the same one edit to `compose.yaml`. Try your file editing tool at most twice. If the file has not changed, use the second pattern under "Writing a file through the shell" in `agent/CODER-GUIDE.md` ("To change part of a file"): as the old lines take the two lines `  frontend:` and `    build:` exactly as they are in `compose.yaml` now, and as the new lines take the whole block from this spec, then one empty line, then the same two lines. Run the byte check from the guide afterwards.
- Do not send `echo` commands. Then run the acceptance commands and write your report as a new section `## Attempt 3` at the end of the existing report file.
