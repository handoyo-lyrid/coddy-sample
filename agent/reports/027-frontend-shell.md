## Attempt 1

Status: DONE

### Files changed
- frontend/src/StatusPage.tsx: new. The status view from App.tsx, moved here: `REFRESH_MILLISECONDS = 10000` (exported, with a doc comment) replaces the bare number in the `setInterval` call, the props interface is `StatusPageProps` and the component `StatusPage`, the outer element is a `<section>` and the `Moments` `<h1>` is gone (it now lives in the shell), and the props interface, `stateText` and the component each carry a doc comment. Everything else behaves as before.
- frontend/src/StatusPage.test.tsx: new. The exact content from the spec (5 tests).
- frontend/src/App.tsx: replaced whole. Now the page shell: `Moments` heading, two buttons that choose between the library (first) and the status view, and the two views wrapped in `data-view` divs, the hidden one toggled with the `hidden` attribute. The views come in as props with the real components as defaults.
- frontend/src/App.test.tsx: replaced whole. The exact content from the spec (4 tests).
- frontend/src/styles.css: `main` max-width 32rem -> 48rem; added the `nav` block with the pressed-button rule at the end.

### Commands run
- `docker compose build frontend-test`: exit code 0. `Image moments-frontend-test Built`.
- `docker compose run --rm frontend-test`: exit code 0. `Test Files 5 passed (5)`, `Tests 53 passed (53)`.
- `docker compose run --rm frontend-test npm run typecheck`: exit code 0, no output.
- `docker compose build frontend`: exit code 0. `Image moments-frontend Built`.
- `git grep --no-index -c "loadStatus" -- frontend/src/App.tsx`: prints nothing, exit code 1.
- `git grep --no-index -c "REFRESH_MILLISECONDS" -- frontend/src/StatusPage.tsx`: prints `frontend/src/StatusPage.tsx:3`, exit code 0.

### Review notes addressed
None (attempt 1).

### Notes
None. The files were written with the file tool; they are LF, no BOM, and end with one newline. No `frontend/node_modules` or `frontend/dist` on the host. The untracked `agent/run.lock` predates this task and was left alone.
