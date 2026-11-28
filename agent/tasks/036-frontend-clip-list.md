# 036: List of a video's clips

## Goal
A React component, `ClipList`, in `frontend/src/ClipList.tsx`: it shows the clips that were cut from one video, says how the export of each is going, and offers a download link for every clip that is ready. This task adds the component, its tests and its styles. A later task puts it on the page; `Library.tsx` does not change here.

## Context
- A clip is exported in the background. A new clip has the status `processing`; a little later it is `ready` (it then has a file) or `failed` (it then has an `error`). So while any clip in the list is `processing`, the component asks for the list again every 3 seconds, and stops by itself when none is.
- The page around the list knows when a new clip was created (the editor tells it). It makes the list load again by changing a number it passes in, `reloadKey`. The list does not care what the number is, only that it changed.
- The list talks to the backend only through `listClips(videoId)` from `frontend/src/clips.ts`, which comes in as a prop with the real function as the default, so tests can pass a fake. Read `clips.ts` first: it also has the types `Clip` and `ClipPage` and the helpers `clipDownloadUrl` and `formatPosition`. `formatSize` is in `frontend/src/videos.ts`.
- `frontend/src/Library.tsx` loads and polls its list in the same way (a `refresh` made with `useCallback`, one effect that loads, one effect that runs an interval while something is `processing`). Imitate it.

## Files

### Create `frontend/src/ClipList.tsx`

Exports:

```ts
export const POLL_MILLISECONDS = 3000;

export default function ClipList(props: ClipListProps)
```

Props (an interface `ClipListProps`, not exported; give every field a comment):

```ts
interface ClipListProps {
  videoId: string;
  reloadKey?: number;
  list?: (videoId: string) => Promise<ClipPage>;
}
```

- `videoId`: the video whose clips are shown.
- `reloadKey`: the page changes this number when the list should be loaded again, for example after a new clip. Defaults to 0.
- `list`: fetches the clips; defaults to `listClips`.

**State** (two `useState` values): `page` (`ClipPage | null`, starts as `null`: the last list from the server) and `loadError` (`string | null`, starts as `null`: why the last request failed).

**Loading.** A function `refresh` (made with `useCallback`, depending on `list` and `videoId`): call `list(videoId)`; on success set `page` to the result and `loadError` to `null`; if it throws, set `loadError` to the error's message (`error.message` when the thrown value is an `Error`, otherwise `unknown error`) and leave `page` as it is.

- One `useEffect` calls `refresh()`. Its dependency list is `[refresh, reloadKey]`. `reloadKey` is not used inside the effect; it is in the list so that a new value runs the effect again. Say that in a comment.
- A second `useEffect`: work out whether any clip in `page.items` has the status `processing` (false while `page` is `null`). When that is true, start `setInterval(refresh, POLL_MILLISECONDS)` and clear it in the effect's cleanup. When it is false, start nothing. The effect depends on that true-or-false value and on `refresh`.

**What it shows**, from top to bottom. Texts and class names must be exactly these; the tests and the stylesheet depend on them.

1. `<section className="clip-list">` around everything, starting with `<h4>Clips of this video</h4>`.
2. Only when `loadError` is not null: `<p className="load-error">The clips could not be loaded: ERROR</p>`.
3. Only when `page` is null and `loadError` is null: `<p>Loading...</p>`.
4. Only when `page` is not null and has no items: `<p>No clips yet.</p>`.
5. Only when `page` has items: `<ul>` with one `<li key={clip.id} data-state={clip.status}>` per clip, in the order the server gave. Inside each `<li>`, in this order:
   - `<span className="clip-title">` with the clip's name.
   - `<span className="clip-details">` with the details line (below).
   - Only when the state text (below) is not null: `<span className="clip-state">` with the state text.
   - Only when the status is `ready` and `clipDownloadUrl(clip)` is not null: `<a href={that address} download aria-label={"Download " + clip.name}>Download</a>`.

**The details line** (a helper function that takes a `Clip` and returns a string): `formatPosition(start_seconds)`, the word `to` with a space on each side, `formatPosition(end_seconds)`. When `size_bytes` is not null, add a space, a hyphen, a space and `formatSize(size_bytes)`. Examples: `0:10.0 to 0:20.0 - 1.5 KB` for a ready clip, `0:10.0 to 0:20.0` for one that has no file yet.

**The state text** (a helper function that takes a `Clip` and returns a string or null):

| Status | Text |
|---|---|
| `processing` | `Exporting...` |
| `failed` | `Failed: ERROR` with the clip's `error`, or just `Failed` when `error` is null or empty |
| `ready` | null |

### Create `frontend/src/ClipList.test.tsx`
Exactly this content:

```tsx
import { act, render, screen, waitFor } from "@testing-library/react";

import ClipList from "./ClipList";
import type { Clip, ClipPage } from "./clips";

/** A clip as the API would return it, with the given fields changed. */
function clip(changes: Partial<Clip> = {}): Clip {
  return {
    id: "c1",
    video_id: "v1",
    name: "First steps",
    start_seconds: 10,
    end_seconds: 20,
    status: "ready",
    duration_seconds: 10,
    width: 640,
    height: 360,
    size_bytes: 1536,
    error: null,
    created_at: "2026-11-28T10:00:00Z",
    file_url: "/api/clips/c1/file",
    ...changes,
  };
}

function pageOf(...items: Clip[]): ClipPage {
  return { items, total: items.length };
}

const EXPORTING = clip({ id: "c2", name: "Sand castle", status: "processing", duration_seconds: null, width: null, height: null, size_bytes: null, file_url: null });

describe("ClipList", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it("shows a waiting message before the first result", () => {
    render(<ClipList videoId="v1" list={() => new Promise<ClipPage>(() => {})} />);
    expect(screen.getByRole("heading", { name: "Clips of this video" })).toBeTruthy();
    expect(screen.getByText("Loading...")).toBeTruthy();
  });

  it("asks for the clips of its video", async () => {
    const list = vi.fn(async () => pageOf());
    render(<ClipList videoId="v7" list={list} />);
    expect(await screen.findByText("No clips yet.")).toBeTruthy();
    expect(list).toHaveBeenCalledWith("v7");
    expect(screen.queryByText("Loading...")).toBeNull();
  });

  it("shows a ready clip with its part of the video, its size and a download link", async () => {
    render(<ClipList videoId="v1" list={async () => pageOf(clip())} />);
    expect(await screen.findByText("First steps")).toBeTruthy();
    expect(screen.getByText("0:10.0 to 0:20.0 - 1.5 KB")).toBeTruthy();
    const link = screen.getByRole("link", { name: "Download First steps" });
    expect(link.getAttribute("href")).toBe("/api/clips/c1/file?download=true");
    expect(link.hasAttribute("download")).toBe(true);
  });

  it("shows how the export of a clip is going, without a download link", async () => {
    const failed = clip({ id: "c3", name: "Too dark", status: "failed", error: "TranscodeError: ffmpeg failed: boom", size_bytes: null, file_url: null });
    render(<ClipList videoId="v1" list={async () => pageOf(EXPORTING, failed)} />);
    expect(await screen.findByText("Sand castle")).toBeTruthy();
    expect(screen.getByText("Exporting...")).toBeTruthy();
    expect(screen.getByText("Failed: TranscodeError: ffmpeg failed: boom")).toBeTruthy();
    expect(screen.getAllByText("0:10.0 to 0:20.0")).toHaveLength(2);
    expect(screen.queryByRole("link")).toBeNull();
  });

  it("shows why the clips could not be loaded", async () => {
    render(<ClipList videoId="v1" list={async () => { throw new Error("database is down"); }} />);
    expect(await screen.findByText("The clips could not be loaded: database is down")).toBeTruthy();
    expect(screen.queryByText("Loading...")).toBeNull();
  });

  it("asks again every 3 seconds while a clip is exporting, and stops when none is", async () => {
    vi.useFakeTimers();
    const answers = [pageOf(EXPORTING), pageOf(EXPORTING), pageOf(clip({ id: "c2", name: "Sand castle", file_url: "/api/clips/c2/file" }))];
    const list = vi.fn(async () => answers.shift() ?? pageOf());
    render(<ClipList videoId="v1" list={list} />);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(0);
    });
    expect(list).toHaveBeenCalledTimes(1);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(3000);
    });
    expect(list).toHaveBeenCalledTimes(2);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(3000);
    });
    expect(list).toHaveBeenCalledTimes(3);
    expect(screen.getByRole("link", { name: "Download Sand castle" })).toBeTruthy();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(9000);
    });
    expect(list).toHaveBeenCalledTimes(3);
  });

  it("loads again when the page around it says so", async () => {
    const list = vi.fn(async () => pageOf());
    const { rerender } = render(<ClipList videoId="v1" reloadKey={0} list={list} />);
    await screen.findByText("No clips yet.");
    expect(list).toHaveBeenCalledTimes(1);
    rerender(<ClipList videoId="v1" reloadKey={1} list={list} />);
    await waitFor(() => expect(list).toHaveBeenCalledTimes(2));
    rerender(<ClipList videoId="v1" reloadKey={1} list={list} />);
    expect(list).toHaveBeenCalledTimes(2);
  });

  it("loads the clips of another video when the video changes", async () => {
    const list = vi.fn(async (videoId: string) => pageOf(clip({ id: videoId, name: `clip of ${videoId}` })));
    const { rerender } = render(<ClipList videoId="v1" list={list} />);
    expect(await screen.findByText("clip of v1")).toBeTruthy();
    rerender(<ClipList videoId="v2" list={list} />);
    expect(await screen.findByText("clip of v2")).toBeTruthy();
    expect(list).toHaveBeenLastCalledWith("v2");
  });
});
```

### Change `frontend/src/styles.css`
Add this block at the end of the file, after one empty line. Do not change the rules that are already there.

```css
/* Clips of a video (ClipList.tsx) */

.clip-list {
  margin-top: 1rem;
}

.clip-list h4 {
  margin: 0.5rem 0;
}

.clip-list ul {
  list-style: none;
  margin: 0;
  padding: 0;
}

.clip-list li {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 0.25rem 1rem;
  padding: 0.5rem 0;
  border-top: 1px solid color-mix(in srgb, currentColor 20%, transparent);
}

.clip-title {
  font-weight: 600;
  overflow-wrap: anywhere;
}

.clip-details,
.clip-state {
  font-size: 0.9rem;
}

.clip-list li[data-state="failed"] .clip-state {
  color: #cf222e;
}

/* The download link sits at the right end of its row. */
.clip-list a {
  margin-left: auto;
}
```

## Constraints
- TypeScript 7 in strict mode, React 19, Vitest 5 with Testing Library. `describe`, `it`, `expect` and `vi` are globals in tests.
- No new dependencies. Do not change `frontend/package.json` or `frontend/package-lock.json`.
- Do not create or change any file other than the three named above and your report. In particular do not change `frontend/src/Library.tsx`, `frontend/src/ClipEditor.tsx`, `frontend/src/clips.ts` or `frontend/src/videos.ts`.
- No inline styles. No other class names than the ones named above.
- A comment may only give a reason that this spec gives. Do not invent reasons.
- When you finish there must be no `frontend/node_modules` and no `frontend/dist` folder on the host.

## Settings
- runMinutes: 9
- reason: this machine has no dispatcher, so the supervisor starts the coder in the foreground, and its tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order.

- `docker compose build frontend-test`: exit code 0.
- `docker compose run --rm frontend-test`: exit code 0, and the output contains `87 passed`. (Before this task it reports `79 passed`.)
- `docker compose run --rm frontend-test npm run typecheck`: exit code 0.
- `git grep --no-index -c "clip-title" -- frontend/src/styles.css`: prints `frontend/src/styles.css:` followed by a number that is at least 1, exit code 0.
