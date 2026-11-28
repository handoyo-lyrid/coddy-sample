# 007: Status page

## Goal
The frontend shows a status page: one row each for the backend, the database and the object storage, saying whether it is reachable. The page asks the backend's health endpoint when it opens, again every 10 seconds, and when the person presses a button.

## Context
- Nothing is installed on the host. Node runs only in containers. Do not run `npm`, `npx` or `node` on the host.
- `frontend/` already has the toolchain (React 19, TypeScript, Vite, Vitest with `globals: true`) and a placeholder `src/App.tsx` with one test. You replace the placeholder and its test.
- The backend endpoint is `GET /api/health`. It always answers with JSON of this shape, with HTTP 200 when everything is fine and HTTP 503 when something is not:

  ```json
  {"status": "ok", "checks": {"database": {"status": "ok"}, "storage": {"status": "ok"}}}
  ```

  A failing check looks like `{"status": "error", "detail": "EndpointConnectionError"}`. HTTP 503 with this body is a normal answer, not a failure of the request.
- Decided behaviour:
  - If the request fails, or the answer is not JSON, or the JSON has no `checks` object, the backend is reported as `error` with the detail `unreachable`, and the database and the storage are reported as `unknown` (the page cannot ask about them).
  - Otherwise the backend is `ok`, and the database and the storage are taken from `checks`. A check that is missing, or whose `status` is neither `"ok"` nor `"error"`, is `unknown`.
- The two test files below are given complete. They are the definition of done for the code you write. Do not change them.

## Files
Use LF line endings and no byte-order mark in every file. Create and edit files with your file tool, not with shell commands. Use only ASCII characters (write `...` as three full stops).

### Create `frontend/src/health.ts`
Exports, with exactly these names and shapes:

```ts
export type CheckState = "ok" | "error" | "unknown";

export interface StatusRow {
  key: "backend" | "database" | "storage";
  label: string;
  state: CheckState;
  detail: string | null;
}

export async function loadStatus(fetchFn: typeof fetch = fetch): Promise<StatusRow[]>
```

`loadStatus`:
- calls `fetchFn("/api/health", { headers: { Accept: "application/json" } })` and then `response.json()`. It does not look at the HTTP status code;
- never throws and never rejects. If the call or `response.json()` throws, or the parsed body is not an object, or its `checks` is not an object, it returns the "unreachable" rows shown under Examples;
- otherwise returns exactly three rows, in this order, with these labels:
  1. `key: "backend"`, `label: "Backend"`, `state: "ok"`, `detail: null`;
  2. `key: "database"`, `label: "Database"`, from `checks.database`;
  3. `key: "storage"`, `label: "Object storage"`, from `checks.storage`;
- a check with `status === "ok"` gives `state: "ok"`, `detail: null`. A check with `status === "error"` gives `state: "error"` and `detail` equal to the check's `detail` if that is a string, otherwise `null`. Anything else gives `state: "unknown"`, `detail: null`.

Type the parsed body as `unknown` and narrow it with `typeof` checks. Do not use `any`.

### Replace `frontend/src/App.tsx`
A default-exported function component `App` with one optional prop:

```ts
interface AppProps {
  load?: () => Promise<StatusRow[]>;
}
```

`load` defaults to `loadStatus` from `./health`. Tests pass their own `load`.

Behaviour:
- State `rows`, of type `StatusRow[] | null`, starting as `null`.
- A function `refresh` (made with `useCallback`, depending on `load`) that awaits `load()` and stores the result in `rows`.
- One `useEffect` that calls `refresh()` once when the component mounts, starts `setInterval` to call `refresh()` every 10000 milliseconds, and clears the interval in its cleanup function.

Markup, in this order inside one `<main>`:
1. `<h1>Moments</h1>`
2. `<h2>System status</h2>`
3. While `rows` is `null`: `<p>Checking...</p>`. Otherwise: `<ul className="status-list">` with one `<li>` per row, in the order of `rows`. Each `<li>` has `key={row.key}`, the attribute `data-state={row.state}`, and two children: `<span className="status-name">` containing `row.label`, and `<span className="status-state">` containing the state text.
4. `<button type="button">Check again</button>`, which calls `refresh()` when clicked. It is shown always, also while `rows` is `null`.

State text: `OK` for `ok`; `Unknown` for `unknown`; for `error`, `Error (<detail>)` when `detail` is a non-empty string (for example `Error (unreachable)`), otherwise `Error`.

### Create `frontend/src/styles.css`
Exactly:

```css
:root {
  color-scheme: light dark;
  font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  line-height: 1.5;
}

body {
  margin: 0;
}

main {
  max-width: 32rem;
  margin: 3rem auto;
  padding: 0 1rem;
}

h2 {
  font-size: 1rem;
  font-weight: 600;
}

.status-list {
  list-style: none;
  margin: 1rem 0;
  padding: 0;
  border: 1px solid color-mix(in srgb, currentColor 20%, transparent);
  border-radius: 0.5rem;
}

.status-list li {
  display: flex;
  justify-content: space-between;
  gap: 1rem;
  padding: 0.75rem 1rem;
}

.status-list li + li {
  border-top: 1px solid color-mix(in srgb, currentColor 20%, transparent);
}

.status-state::before {
  content: "";
  display: inline-block;
  width: 0.6rem;
  height: 0.6rem;
  margin-right: 0.5rem;
  border-radius: 50%;
  background: #8a8a8a;
}

li[data-state="ok"] .status-state::before {
  background: #1a7f37;
}

li[data-state="error"] .status-state::before {
  background: #cf222e;
}

button {
  font: inherit;
  padding: 0.4rem 0.9rem;
  cursor: pointer;
}
```

### Change `frontend/src/main.tsx`
Add one import line, `import "./styles.css";`, directly after the line `import App from "./App";`. Change nothing else.

### Create `frontend/src/health.test.ts`
Exactly:

```ts
import { loadStatus } from "./health";

function fakeFetch(body: unknown, status = 200): typeof fetch {
  return (async () => new Response(JSON.stringify(body), { status })) as typeof fetch;
}

const UNREACHABLE = [
  { key: "backend", label: "Backend", state: "error", detail: "unreachable" },
  { key: "database", label: "Database", state: "unknown", detail: null },
  { key: "storage", label: "Object storage", state: "unknown", detail: null },
];

describe("loadStatus", () => {
  it("reports everything ok", async () => {
    const rows = await loadStatus(fakeFetch({ status: "ok", checks: { database: { status: "ok" }, storage: { status: "ok" } } }));
    expect(rows).toEqual([
      { key: "backend", label: "Backend", state: "ok", detail: null },
      { key: "database", label: "Database", state: "ok", detail: null },
      { key: "storage", label: "Object storage", state: "ok", detail: null },
    ]);
  });

  it("reports a failing check from a 503 response", async () => {
    const rows = await loadStatus(fakeFetch({ status: "degraded", checks: { database: { status: "ok" }, storage: { status: "error", detail: "EndpointConnectionError" } } }, 503));
    expect(rows[0]).toEqual({ key: "backend", label: "Backend", state: "ok", detail: null });
    expect(rows[2]).toEqual({ key: "storage", label: "Object storage", state: "error", detail: "EndpointConnectionError" });
  });

  it("reports the backend unreachable when fetch fails", async () => {
    const failing = (async () => { throw new TypeError("Failed to fetch"); }) as typeof fetch;
    expect(await loadStatus(failing)).toEqual(UNREACHABLE);
  });

  it("reports the backend unreachable when the body is not JSON", async () => {
    const html = (async () => new Response("<html>Bad Gateway</html>", { status: 502 })) as typeof fetch;
    expect(await loadStatus(html)).toEqual(UNREACHABLE);
  });

  it("reports the backend unreachable when the body has no checks", async () => {
    expect(await loadStatus(fakeFetch({ detail: "Not Found" }, 404))).toEqual(UNREACHABLE);
  });

  it("reports a missing check as unknown", async () => {
    const rows = await loadStatus(fakeFetch({ status: "ok", checks: { database: { status: "ok" } } }));
    expect(rows[2]).toEqual({ key: "storage", label: "Object storage", state: "unknown", detail: null });
  });

  it("requests /api/health", async () => {
    const calls: unknown[] = [];
    const recording = (async (input: RequestInfo | URL) => { calls.push(input); return new Response("{}"); }) as typeof fetch;
    await loadStatus(recording);
    expect(calls).toEqual(["/api/health"]);
  });
});
```

### Replace `frontend/src/App.test.tsx`
Exactly:

```tsx
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";

import App from "./App";
import type { StatusRow } from "./health";

const MIXED: StatusRow[] = [
  { key: "backend", label: "Backend", state: "ok", detail: null },
  { key: "database", label: "Database", state: "ok", detail: null },
  { key: "storage", label: "Object storage", state: "error", detail: "EndpointConnectionError" },
];

const UNREACHABLE: StatusRow[] = [
  { key: "backend", label: "Backend", state: "error", detail: "unreachable" },
  { key: "database", label: "Database", state: "unknown", detail: null },
  { key: "storage", label: "Object storage", state: "unknown", detail: null },
];

describe("App", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it("shows the product name and a waiting message before the first result", () => {
    render(<App load={() => new Promise<StatusRow[]>(() => {})} />);
    expect(screen.getByRole("heading", { name: "Moments" })).toBeTruthy();
    expect(screen.getByText("Checking...")).toBeTruthy();
  });

  it("shows one row per service with its state", async () => {
    render(<App load={async () => MIXED} />);
    expect(await screen.findByText("Object storage")).toBeTruthy();
    expect(screen.getByText("Backend")).toBeTruthy();
    expect(screen.getByText("Database")).toBeTruthy();
    expect(screen.getAllByText("OK")).toHaveLength(2);
    expect(screen.getByText("Error (EndpointConnectionError)")).toBeTruthy();
    expect(screen.queryByText("Checking...")).toBeNull();
  });

  it("shows unknown for services it cannot ask about", async () => {
    render(<App load={async () => UNREACHABLE} />);
    expect(await screen.findByText("Error (unreachable)")).toBeTruthy();
    expect(screen.getAllByText("Unknown")).toHaveLength(2);
  });

  it("loads again when the button is pressed", async () => {
    const load = vi.fn(async () => MIXED);
    render(<App load={load} />);
    await screen.findByText("Backend");
    expect(load).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: "Check again" }));
    await waitFor(() => expect(load).toHaveBeenCalledTimes(2));
  });

  it("loads again every 10 seconds", async () => {
    vi.useFakeTimers();
    const load = vi.fn(async () => MIXED);
    render(<App load={load} />);
    expect(load).toHaveBeenCalledTimes(1);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(10000);
    });
    expect(load).toHaveBeenCalledTimes(2);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(10000);
    });
    expect(load).toHaveBeenCalledTimes(3);
  });
});
```

## Examples
`loadStatus` when the backend answers that everything is fine:

```json
[
  {"key": "backend", "label": "Backend", "state": "ok", "detail": null},
  {"key": "database", "label": "Database", "state": "ok", "detail": null},
  {"key": "storage", "label": "Object storage", "state": "ok", "detail": null}
]
```

`loadStatus` when the backend cannot be reached (the "unreachable" rows):

```json
[
  {"key": "backend", "label": "Backend", "state": "error", "detail": "unreachable"},
  {"key": "database", "label": "Database", "state": "unknown", "detail": null},
  {"key": "storage", "label": "Object storage", "state": "unknown", "detail": null}
]
```

What a person reads on the page in the second case: `Backend  Error (unreachable)`, `Database  Unknown`, `Object storage  Unknown`.

## Constraints
- TypeScript in strict mode; `npm run typecheck` must report nothing. No `any`, no `@ts-ignore`, no `eslint-disable`.
- Dependencies allowed: none new. Do not change `frontend/package.json` or `frontend/package-lock.json`.
- Do not change the two test files after creating them with the content above. If you believe a test is wrong, say so in your report and stop.
- Do not create or change any file other than the ones named above and your report. In particular do not change `frontend/Dockerfile`, `frontend/vite.config.ts`, `frontend/tsconfig.json`, `frontend/index.html`, `compose.yaml`, `backend/`, `AGENTS.md`, `.vscode/tasks.json` or anything under `agent/` except your report.
- When you finish there must be no `frontend/node_modules` and no `frontend/dist` folder on the host.

## Settings
- runMinutes: 9
- reason: the dispatch skill requires the coder to run in the foreground, and the supervisor's tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order. The image must be rebuilt first, because the tests run from the image, not from the folder.

- `docker compose build frontend-test`: exit code 0.
- `docker compose run --rm frontend-test`: exit code 0, and the output contains `12 passed`. (Before this task it reports 1 passed.)
- `docker compose run --rm frontend-test npm run typecheck`: exit code 0.
- `docker compose run --rm frontend-test npm run build`: exit code 0, and the output contains `built in`.
