# 035: Clip editor

## Goal
A React component, `ClipEditor`, in `frontend/src/ClipEditor.tsx`: under a playing video a person marks where a clip starts and where it ends, gives it a name, and sends it off for export. This task adds the component, its tests and its styles. A later task puts it on the page; `Library.tsx` does not change here.

## Context
- The editor does not own the video player. The page around it hands it a function, `getPosition`, that says where the player is right now, in seconds. "Set start" and "Set end" ask that function. This keeps the editor testable without a real video.
- A person finds the moment with the player's own controls, with the picture to judge by, presses "Set start", plays on, presses "Set end". Two number fields allow correcting the marks by tenths of a second. A bar shows which part of the video is marked.
- Sending the clip goes through `createClip` from `frontend/src/clips.ts`, which already exists. It comes in as a prop with the real function as the default, so tests can pass a fake. Read `clips.ts` first: it also has the types `Clip` and `NewClip` and the helper `formatPosition`.
- The backend refuses a clip shorter than half a second and a clip without a name. The editor says so before a person can send one, by disabling the button and showing a hint.
- Imitate `frontend/src/Library.tsx` for the general style of a component and its comments.

## Files

### Create `frontend/src/ClipEditor.tsx`

Exports:

```ts
export const MIN_CLIP_SECONDS = 0.5;

export default function ClipEditor(props: ClipEditorProps)
```

Props (an interface `ClipEditorProps`, not exported; give every field a comment):

```ts
interface ClipEditorProps {
  video: Video;
  getPosition: () => number;
  onCreated: (clip: Clip) => void;
  create?: (clip: NewClip) => Promise<Clip>;
}
```

- `video`: the video the clip is cut from. It is ready, so its length is known.
- `getPosition`: where the player is right now, in seconds.
- `onCreated`: called with the new clip once the API has accepted it.
- `create`: sends the clip to the API; defaults to `createClip`.

`const length = video.duration_seconds ?? 0` is the length of the video in seconds.

**State** (five `useState` values):

| Name | Type | Starts as | Meaning |
|---|---|---|---|
| `start` | `number` | `0` | Where the clip starts, in seconds. |
| `end` | `number` | `length` | Where the clip ends, in seconds. At first the whole video is marked. |
| `name` | `string` | `""` | What the person typed as the name. |
| `busy` | `boolean` | `false` | True while a clip is being sent. |
| `error` | `string \| null` | `null` | Why the last sending failed, or null. |

**Two helper functions** outside the component, each with a doc comment:

- `toMark(seconds: number, length: number): number`: round to a tenth of a second (`Math.round(seconds * 10) / 10`), then keep the value between 0 and `length`.
- `problemWith(name: string, start: number, end: number): string | null`: what still keeps the clip from being exported, in words for the person. Check in this order: if `end - start` is less than `MIN_CLIP_SECONDS`, return `A clip must be at least half a second long.`; if `name.trim()` is empty, return `Give the clip a name.`; otherwise return `null`.

**Setting the marks:**

- The "Set start" button sets `start` to `toMark(getPosition(), length)`. The "Set end" button does the same for `end`.
- Each number field, when changed: read `event.target.value`. If it is empty (after `trim()`) or `Number(value)` is `NaN`, change nothing. Otherwise set the mark to `toMark(Number(value), length)`.

**Sending the clip** (the "Export clip" button), in this order:

1. Set `busy` to true and `error` to null.
2. `await create({ video_id: video.id, name: name.trim(), start_seconds: start, end_seconds: end })`.
3. When it succeeds: set `name` to `""`, then call `onCreated` with the clip. The marks stay as they are, because the next clip is often nearby.
4. When it throws: set `error` to the error's message (`error.message` when the thrown value is an `Error`, otherwise `unknown error`). The name stays as typed.
5. In both cases set `busy` back to false at the end (`finally`).

**What it shows**, from top to bottom. Texts and class names must be exactly these; the tests and the stylesheet depend on them.

1. `<section className="clip-editor">` around everything, starting with `<h4>New clip</h4>`.
2. The bar: `<div className="clip-bar">` containing `<div className="clip-bar-range" style={{ left: ..., width: ... }} />`. `left` is `start / length * 100` followed by `%`; `width` is `(end - start) / length * 100` followed by `%`, and never negative. When `length` is 0 both are `0%`. This inline style is the one place where a style attribute is allowed, because the values change with the marks.
3. `<p className="clip-range">` with the text `START to END (LENGTH seconds)`, where START and END are `formatPosition(start)` and `formatPosition(end)` and LENGTH is `(end - start).toFixed(1)`, never negative. Example: `0:10.0 to 0:20.3 (10.3 seconds)`.
4. `<div className="clip-marks">` with four things in this order:
   - `<label>` with the text `Start (seconds)` and inside it `<input type="number" min={0} max={length} step={0.1} value={start} ... />`
   - `<button type="button">Set start</button>`
   - `<label>` with the text `End (seconds)` and inside it the same kind of input for `end`
   - `<button type="button">Set end</button>`
5. `<label className="clip-name">` with the text `Name` and inside it `<input type="text" maxLength={200} value={name} ... />`.
6. `<button type="button">Export clip</button>`. It is disabled while `busy` is true or `problemWith(name, start, end)` is not null.
7. Only when `problemWith(...)` is not null: `<p className="clip-hint">` with that text.
8. Only when `error` is not null: `<p className="clip-error">Export failed: ERROR</p>`.

### Create `frontend/src/ClipEditor.test.tsx`
Exactly this content:

```tsx
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";

import ClipEditor from "./ClipEditor";
import type { Clip, NewClip } from "./clips";
import type { Video } from "./videos";

/** A ready video of 30 seconds. */
const VIDEO: Video = {
  id: "v1",
  filename: "beach.mp4",
  status: "ready",
  size_bytes: 329370,
  duration_seconds: 30,
  width: 640,
  height: 360,
  recorded_at: null,
  created_at: "2026-11-28T10:00:00Z",
  error: null,
  thumbnail_url: "/api/videos/v1/thumbnail",
  preview_url: "/api/videos/v1/preview",
};

/** The clip the API would answer with for what was asked. */
function made(asked: NewClip): Clip {
  return {
    id: "c1",
    ...asked,
    status: "processing",
    duration_seconds: null,
    width: null,
    height: null,
    size_bytes: null,
    error: null,
    created_at: "2026-11-28T10:05:00Z",
    file_url: null,
  };
}

/** A promise that the test settles by hand, to stand in for a slow request. */
function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

/** Render the editor with a player that stands at the given positions, one per press of a "Set" button. */
function renderEditor(positions: number[] = [], create: (clip: NewClip) => Promise<Clip> = async (asked) => made(asked)) {
  const onCreated = vi.fn();
  const getPosition = () => positions.shift() ?? 0;
  const view = render(<ClipEditor video={VIDEO} getPosition={getPosition} onCreated={onCreated} create={create} />);
  return { ...view, onCreated };
}

function typeName(name: string) {
  fireEvent.change(screen.getByLabelText("Name"), { target: { value: name } });
}

const exportButton = () => screen.getByRole("button", { name: "Export clip" }) as HTMLButtonElement;

describe("ClipEditor", () => {
  it("marks the whole video at first", () => {
    renderEditor();
    expect(screen.getByRole("heading", { name: "New clip" })).toBeTruthy();
    expect(screen.getByText("0:00.0 to 0:30.0 (30.0 seconds)")).toBeTruthy();
    expect((screen.getByLabelText("Start (seconds)") as HTMLInputElement).value).toBe("0");
    expect((screen.getByLabelText("End (seconds)") as HTMLInputElement).value).toBe("30");
  });

  it("takes the start and the end from the player, rounded to a tenth of a second", () => {
    renderEditor([10.04, 20.26]);
    fireEvent.click(screen.getByRole("button", { name: "Set start" }));
    fireEvent.click(screen.getByRole("button", { name: "Set end" }));
    expect(screen.getByText("0:10.0 to 0:20.3 (10.3 seconds)")).toBeTruthy();
    expect((screen.getByLabelText("Start (seconds)") as HTMLInputElement).value).toBe("10");
    expect((screen.getByLabelText("End (seconds)") as HTMLInputElement).value).toBe("20.3");
  });

  it("keeps the marks inside the video", () => {
    renderEditor([-2, 31.5]);
    fireEvent.click(screen.getByRole("button", { name: "Set start" }));
    fireEvent.click(screen.getByRole("button", { name: "Set end" }));
    expect(screen.getByText("0:00.0 to 0:30.0 (30.0 seconds)")).toBeTruthy();
  });

  it("lets a person correct the marks by typing", () => {
    renderEditor();
    fireEvent.change(screen.getByLabelText("Start (seconds)"), { target: { value: "12.5" } });
    fireEvent.change(screen.getByLabelText("End (seconds)"), { target: { value: "18" } });
    expect(screen.getByText("0:12.5 to 0:18.0 (5.5 seconds)")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("End (seconds)"), { target: { value: "" } });
    expect(screen.getByText("0:12.5 to 0:18.0 (5.5 seconds)")).toBeTruthy();
  });

  it("shows the marked part on the bar", () => {
    const { container } = renderEditor([7.5, 22.5]);
    fireEvent.click(screen.getByRole("button", { name: "Set start" }));
    fireEvent.click(screen.getByRole("button", { name: "Set end" }));
    const range = container.querySelector(".clip-bar .clip-bar-range") as HTMLElement;
    expect(range.style.left).toBe("25%");
    expect(range.style.width).toBe("50%");
  });

  it("asks for a name before a clip can be exported", () => {
    renderEditor();
    expect(exportButton().disabled).toBe(true);
    expect(screen.getByText("Give the clip a name.")).toBeTruthy();
    typeName("   ");
    expect(exportButton().disabled).toBe(true);
    typeName("First steps");
    expect(exportButton().disabled).toBe(false);
    expect(screen.queryByText("Give the clip a name.")).toBeNull();
  });

  it("does not export a clip that is shorter than half a second", () => {
    renderEditor([10, 10.4]);
    typeName("Blink");
    fireEvent.click(screen.getByRole("button", { name: "Set start" }));
    fireEvent.click(screen.getByRole("button", { name: "Set end" }));
    expect(exportButton().disabled).toBe(true);
    expect(screen.getByText("A clip must be at least half a second long.")).toBeTruthy();
  });

  it("sends the clip, hands the answer on, and empties the name for the next one", async () => {
    const create = vi.fn(async (asked: NewClip) => made(asked));
    const { onCreated } = renderEditor([10, 20], create);
    fireEvent.click(screen.getByRole("button", { name: "Set start" }));
    fireEvent.click(screen.getByRole("button", { name: "Set end" }));
    typeName("  First steps ");
    fireEvent.click(exportButton());
    const asked = { video_id: "v1", name: "First steps", start_seconds: 10, end_seconds: 20 };
    await waitFor(() => expect(onCreated).toHaveBeenCalledWith(made(asked)));
    expect(create).toHaveBeenCalledTimes(1);
    expect(create).toHaveBeenCalledWith(asked);
    expect((screen.getByLabelText("Name") as HTMLInputElement).value).toBe("");
    expect(screen.getByText("0:10.0 to 0:20.0 (10.0 seconds)")).toBeTruthy();
  });

  it("cannot be sent twice while the request is on its way", async () => {
    const pending = deferred<Clip>();
    const create = vi.fn(() => pending.promise);
    renderEditor([], create);
    typeName("First steps");
    fireEvent.click(exportButton());
    expect(exportButton().disabled).toBe(true);
    fireEvent.click(exportButton());
    expect(create).toHaveBeenCalledTimes(1);
    await act(async () => {
      pending.resolve(made({ video_id: "v1", name: "First steps", start_seconds: 0, end_seconds: 30 }));
    });
  });

  it("says why an export was refused and keeps what was typed", async () => {
    const create = vi.fn(async () => {
      throw new Error("video is not ready");
    });
    const { onCreated } = renderEditor([], create);
    typeName("First steps");
    fireEvent.click(exportButton());
    expect(await screen.findByText("Export failed: video is not ready")).toBeTruthy();
    expect(onCreated).not.toHaveBeenCalled();
    expect((screen.getByLabelText("Name") as HTMLInputElement).value).toBe("First steps");
    expect(exportButton().disabled).toBe(false);
  });
});
```

### Change `frontend/src/styles.css`
Add this block at the end of the file, after one empty line. Do not change the rules that are already there.

```css
/* Clip editor (ClipEditor.tsx) */

.clip-editor {
  margin-top: 1rem;
  padding-top: 0.5rem;
  border-top: 1px solid color-mix(in srgb, currentColor 20%, transparent);
}

.clip-editor h4 {
  margin: 0.5rem 0;
}

/* The bar stands for the whole video; the coloured part is what the clip will hold. */
.clip-bar {
  position: relative;
  height: 0.6rem;
  border-radius: 0.3rem;
  background: color-mix(in srgb, currentColor 15%, transparent);
}

.clip-bar-range {
  position: absolute;
  top: 0;
  bottom: 0;
  border-radius: 0.3rem;
  background: #1a7f37;
}

.clip-range {
  margin: 0.4rem 0;
  font-size: 0.9rem;
}

.clip-marks {
  display: flex;
  flex-wrap: wrap;
  align-items: end;
  gap: 0.5rem 1rem;
}

.clip-marks label,
.clip-name {
  display: flex;
  flex-direction: column;
  font-size: 0.9rem;
}

.clip-marks input {
  width: 6rem;
  font: inherit;
}

.clip-name {
  margin: 0.75rem 0;
}

.clip-name input {
  font: inherit;
}

.clip-hint {
  font-size: 0.9rem;
}

.clip-error {
  color: #cf222e;
}
```

## Constraints
- TypeScript 7 in strict mode, React 19, Vitest 5 with Testing Library. `describe`, `it`, `expect` and `vi` are globals in tests.
- No new dependencies. Do not change `frontend/package.json` or `frontend/package-lock.json`.
- Do not create or change any file other than the three named above and your report. In particular do not change `frontend/src/Library.tsx`, `frontend/src/clips.ts` or `frontend/src/videos.ts`.
- No inline styles except the one on `clip-bar-range`. No other class names than the ones named above.
- When you finish there must be no `frontend/node_modules` and no `frontend/dist` folder on the host.

## Settings
- runMinutes: 9
- reason: this machine has no dispatcher, so the supervisor starts the coder in the foreground, and its tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order.

- `docker compose build frontend-test`: exit code 0.
- `docker compose run --rm frontend-test`: exit code 0, and the output contains `79 passed`. (Before this task it reports `69 passed`.)
- `docker compose run --rm frontend-test npm run typecheck`: exit code 0.
- `git grep --no-index -c "clip-bar-range" -- frontend/src/styles.css`: prints `frontend/src/styles.css:` followed by a number that is at least 1, exit code 0.
