## Attempt 1

Status: DONE

### Files changed
- `frontend/package.json`: created, exactly as specified.
- `frontend/package-lock.json`: created by `docker compose run --rm frontend-lock`; contains `"lockfileVersion": 3`; left as generated.
- `frontend/tsconfig.json`: created, exactly as specified.
- `frontend/vite.config.ts`: created, exactly as specified.
- `frontend/index.html`: created, exactly as specified.
- `frontend/src/main.tsx`: created, exactly as specified.
- `frontend/src/App.tsx`: created, exactly as specified.
- `frontend/src/App.test.tsx`: created, exactly as specified.
- `frontend/Dockerfile`: created, exactly as specified.
- `frontend/.dockerignore`: created, exactly as specified.
- `compose.yaml`: added `frontend-test` and `frontend-lock` services after `backend-lock` and before the top-level `volumes:` key; nothing else changed.

### Commands run
- `docker compose run --rm frontend-lock`: exit code 0 (`up to date in 29s`). `frontend/package-lock.json` exists and contains `"lockfileVersion": 3`.
- `docker compose build frontend-test`: exit code 0 (`Image moments-frontend-test Built`, 87 packages added).
- `docker compose run --rm frontend-test`: exit code 0; output contains `1 passed` (`Test Files  1 passed (1)`, `Tests  1 passed (1)`).
- `docker compose run --rm frontend-test npm run typecheck`: exit code 0 (`tsc --noEmit`, no output).
- `docker compose run --rm frontend-test npm run build`: exit code 0; output contains `built in` (`built in 323ms`).
- `docker compose config --services`: exit code 0; prints exactly three lines: `storage`, `db`, `backend` (any order).

### Notes
No `frontend/node_modules` or `frontend/dist` folder exists on the host after all commands.