## Attempt 1

Status: DONE

### Files changed
- `frontend/src/health.ts`: new. Exports `CheckState`, `StatusRow`, and `loadStatus(fetchFn)`. Fetches `/api/health` with an `Accept: application/json` header, never throws, narrows the body with `typeof` checks, and returns the unreachable rows (backend `error` detail `unreachable`, database/storage `unknown`) on any failure, otherwise three rows with the backend `ok` and the database/storage rows taken from `checks` (`ok` → `ok` detail null; `error` → `error` detail from the check if a string, otherwise null; anything else → `unknown`).
- `frontend/src/App.tsx`: replaced the placeholder. Default-exported `App` with optional `load` prop (defaults to `loadStatus`), `rows` state starting `null`, `refresh` via `useCallback` depending on `load`, one `useEffect` calling `refresh()` on mount and setting a 10000 ms interval, and the specified markup (`h1`, `h2`, `Checking...` while `rows` is null, otherwise `<ul className="status-list">` with one `<li data-state={...}>` per row, and an always-visible `Check again` button).
- `frontend/src/styles.css`: new, exact content from the spec.
- `frontend/src/main.tsx`: added `import "./styles.css";` directly after the `import App from "./App";` line; nothing else changed.
- `frontend/src/health.test.ts`: new, exact content from the spec.
- `frontend/src/App.test.tsx`: replaced the placeholder test with the exact content from the spec.

All files are LF, no BOM, ASCII only.

### Commands run
- `docker compose build frontend-test`: exit 0. Output ends with `Image moments-frontend-test Built`.
- `docker compose run --rm frontend-test`: exit 0. Output contains `Test Files 2 passed (2)` and `Tests 12 passed (12)`.
- `docker compose run --rm frontend-test npm run typecheck`: exit 0, no output beyond the npm preamble.
- `docker compose run --rm frontend-test npm run build`: exit 0. Output contains `✓ built in 535ms` (and `dist/index.html`, `dist/assets/...`).

### Notes
- The two test files were created exactly as specified and not changed afterwards.
- No host-side `frontend/node_modules` or `frontend/dist` was created; the frontend-test service has no volume mounts, so everything ran inside the image.
