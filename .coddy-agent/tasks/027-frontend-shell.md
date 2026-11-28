# 027: Page shell with two views

## Goal
The page gets two views that a person switches between with two buttons: the library (shown first) and the system status. Until now the page is only the status view, and the library component from the previous task is not on the page at all. After this task `frontend/src/App.tsx` is a small shell that shows both, and the status view lives in its own file.

## Context
- `frontend/src/App.tsx` is the status view today. Its content moves, almost unchanged, to a new file `frontend/src/StatusPage.tsx`. `frontend/src/Library.tsx` already exists and is not changed.
- Both views stay mounted all the time. The one that is not chosen is only hidden, with the HTML attribute `hidden`. The reason: an upload that is running in the library must keep its progress lines while a person looks at the status view. If the library were removed from the page and put back, that state would be lost.
- The shell gets the two views as props, with the real components as defaults, so its tests can pass simple stand-ins and do not start real requests.
- The project has no router and gets none.

## Files

### Create `frontend/src/StatusPage.tsx`
Move the status view here. Start from the content `frontend/src/App.tsx` has now and make exactly these changes:

1. The file starts with a `//` comment that says what the file is for: the system status view, one row each for the backend, the database and the object storage.
2. Add `export const REFRESH_MILLISECONDS = 10000;` with a doc comment (how often the status is asked for again, in milliseconds), and use it in the `setInterval` call instead of the number `10000`.
3. The props interface is named `StatusPageProps` (it was `AppProps`). The component is named `StatusPage` (it was `App`) and stays the default export: `export default function StatusPage({ load = loadStatus }: StatusPageProps)`.
4. In what it returns, the outer `<main>` and `</main>` become `<section>` and `</section>`, and the line `<h1>Moments</h1>` is removed. Everything else inside stays as it is: `<h2>System status</h2>`, the `Checking...` paragraph, the list with the class `status-list`, and the `Check again` button.
5. Add doc comments to the props interface, to the helper `stateText` and to the component.

Do not change how it behaves: it loads once when it appears, again every 10 seconds, and again when the button is pressed.

### Create `frontend/src/StatusPage.test.tsx`
Exactly this content:

```tsx
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";

import StatusPage from "./StatusPage";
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

describe("StatusPage", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it("shows its heading and a waiting message before the first result", () => {
    render(<StatusPage load={() => new Promise<StatusRow[]>(() => {})} />);
    expect(screen.getByRole("heading", { name: "System status" })).toBeTruthy();
    expect(screen.getByText("Checking...")).toBeTruthy();
  });

  it("shows one row per service with its state", async () => {
    render(<StatusPage load={async () => MIXED} />);
    expect(await screen.findByText("Object storage")).toBeTruthy();
    expect(screen.getByText("Backend")).toBeTruthy();
    expect(screen.getByText("Database")).toBeTruthy();
    expect(screen.getAllByText("OK")).toHaveLength(2);
    expect(screen.getByText("Error (EndpointConnectionError)")).toBeTruthy();
    expect(screen.queryByText("Checking...")).toBeNull();
  });

  it("shows unknown for services it cannot ask about", async () => {
    render(<StatusPage load={async () => UNREACHABLE} />);
    expect(await screen.findByText("Error (unreachable)")).toBeTruthy();
    expect(screen.getAllByText("Unknown")).toHaveLength(2);
  });

  it("loads again when the button is pressed", async () => {
    const load = vi.fn(async () => MIXED);
    render(<StatusPage load={load} />);
    await screen.findByText("Backend");
    expect(load).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: "Check again" }));
    await waitFor(() => expect(load).toHaveBeenCalledTimes(2));
  });

  it("loads again every 10 seconds", async () => {
    vi.useFakeTimers();
    const load = vi.fn(async () => MIXED);
    render(<StatusPage load={load} />);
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

### Replace `frontend/src/App.tsx`
The whole file is new. It must contain:

- A `//` comment at the top that says what the file is for: the page shell, with the product name, two buttons that choose the view, and the two views.
- These imports: `useState` from `"react"`, the type `ReactNode` from `"react"`, `Library` from `"./Library"`, `StatusPage` from `"./StatusPage"`.
- `type View = "library" | "status";`
- The props:

  ```ts
  interface AppProps {
    library?: ReactNode;
    status?: ReactNode;
  }
  ```

- The component, as the default export: `export default function App({ library = <Library />, status = <StatusPage /> }: AppProps)`. Its doc comment says that the library is shown first, and why both views stay mounted (see Context).
- One state value: `view`, of type `View`, starting as `"library"`.
- What it returns, in exactly this structure:

  ```tsx
  <main>
    <h1>Moments</h1>
    <nav>
      <button type="button" aria-pressed={view === "library"} onClick={() => setView("library")}>
        Library
      </button>
      <button type="button" aria-pressed={view === "status"} onClick={() => setView("status")}>
        System status
      </button>
    </nav>
    <div data-view="library" hidden={view !== "library"}>
      {library}
    </div>
    <div data-view="status" hidden={view !== "status"}>
      {status}
    </div>
  </main>
  ```

Nothing of the old status code stays in this file: no `loadStatus`, no `StatusRow`, no `useEffect`.

### Replace `frontend/src/App.test.tsx`
The whole file must be exactly:

```tsx
import { useState } from "react";

import { fireEvent, render, screen } from "@testing-library/react";

import App from "./App";

/** A stand-in view that remembers how often its button was pressed. */
function Counter() {
  const [count, setCount] = useState(0);
  return (
    <button type="button" onClick={() => setCount(count + 1)}>
      pressed {count} times
    </button>
  );
}

/** Whether the view with this name is hidden. The name is the `data-view` value of its wrapper. */
function isHidden(container: HTMLElement, name: string): boolean {
  const wrapper = container.querySelector(`[data-view="${name}"]`);
  if (wrapper === null) {
    throw new Error(`no wrapper for the view ${name}`);
  }
  return wrapper.hasAttribute("hidden");
}

describe("App", () => {
  it("shows the product name and the library first", () => {
    const { container } = render(<App library={<p>library view</p>} status={<p>status view</p>} />);
    expect(screen.getByRole("heading", { name: "Moments" })).toBeTruthy();
    expect(isHidden(container, "library")).toBe(false);
    expect(isHidden(container, "status")).toBe(true);
    expect(screen.getByRole("button", { name: "Library" }).getAttribute("aria-pressed")).toBe("true");
    expect(screen.getByRole("button", { name: "System status" }).getAttribute("aria-pressed")).toBe("false");
  });

  it("puts each view inside its own wrapper", () => {
    const { container } = render(<App library={<p>library view</p>} status={<p>status view</p>} />);
    expect(container.querySelector('[data-view="library"]')?.textContent).toBe("library view");
    expect(container.querySelector('[data-view="status"]')?.textContent).toBe("status view");
  });

  it("switches to the status view and back", () => {
    const { container } = render(<App library={<p>library view</p>} status={<p>status view</p>} />);
    fireEvent.click(screen.getByRole("button", { name: "System status" }));
    expect(isHidden(container, "library")).toBe(true);
    expect(isHidden(container, "status")).toBe(false);
    expect(screen.getByRole("button", { name: "System status" }).getAttribute("aria-pressed")).toBe("true");
    expect(screen.getByRole("button", { name: "Library" }).getAttribute("aria-pressed")).toBe("false");
    fireEvent.click(screen.getByRole("button", { name: "Library" }));
    expect(isHidden(container, "library")).toBe(false);
    expect(isHidden(container, "status")).toBe(true);
  });

  it("keeps the library as it was while the status view is shown", () => {
    render(<App library={<Counter />} status={<p>status view</p>} />);
    fireEvent.click(screen.getByText("pressed 0 times"));
    expect(screen.getByText("pressed 1 times")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "System status" }));
    fireEvent.click(screen.getByRole("button", { name: "Library" }));
    expect(screen.getByText("pressed 1 times")).toBeTruthy();
  });
});
```

### Change `frontend/src/styles.css`
Two changes. Leave every other rule as it is.

1. In the rule for `main`, change `max-width: 32rem;` to `max-width: 48rem;`. The library needs more room than the status list did.
2. Add this block at the end of the file, after one empty line:

```css
/* Page shell (App.tsx) */

nav {
  display: flex;
  gap: 0.5rem;
  margin-bottom: 1.5rem;
}

/* The button of the view that is showing. */
nav button[aria-pressed="true"] {
  font-weight: 600;
  text-decoration: underline;
}
```

## Constraints
- TypeScript 7 in strict mode, React 19, Vitest 5 with Testing Library. `describe`, `it`, `expect` and `vi` are globals in tests.
- No new dependencies. Do not change `frontend/package.json` or `frontend/package-lock.json`.
- Do not create or change any file other than the five named above and your report. In particular do not change `frontend/src/Library.tsx`, `frontend/src/Library.test.tsx`, `frontend/src/health.ts`, `frontend/src/videos.ts` or `frontend/src/main.tsx`.
- No inline styles.
- When you finish there must be no `frontend/node_modules` and no `frontend/dist` folder on the host.

## Settings
- runMinutes: 9
- reason: this machine has no dispatcher, so the supervisor starts the coder in the foreground, and its tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order.

- `docker compose build frontend-test`: exit code 0.
- `docker compose run --rm frontend-test`: exit code 0, and the output contains `53 passed`. (Before this task it reports `49 passed`.)
- `docker compose run --rm frontend-test npm run typecheck`: exit code 0.
- `docker compose build frontend`: exit code 0. This builds the page the way it is served.
- `git grep --no-index -c "loadStatus" -- frontend/src/App.tsx`: prints nothing, exit code 1.
- `git grep --no-index -c "REFRESH_MILLISECONDS" -- frontend/src/StatusPage.tsx`: prints `frontend/src/StatusPage.tsx:` followed by a number that is at least 2, exit code 0.
