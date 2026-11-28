# 022: Library view

## Goal
A React component, `Library`, in `frontend/src/Library.tsx`: a person adds videos, sees every video in the library with its state, and plays the ones that are ready. This task adds the component, its tests and its styles. A later task puts it on the page; `App.tsx` does not change here.

## Context
- The component talks to the backend only through two functions from `frontend/src/videos.ts`, which already exists: `listVideos()` and `uploadVideo(file, onProgress)`. Read that file first: it also has the `Video` and `VideoPage` types and the helpers `formatDuration` and `formatSize` that this component uses.
- The two functions come in as props, with the real ones as defaults, so the tests can pass fakes. `frontend/src/App.tsx` does the same with its `load` prop; imitate it for the general style of a component (function component, hooks, no class).
- A video has one of four states. `uploading`: the file is not completely on the server. `processing`: the server is making the thumbnail and the preview, which takes seconds to minutes. `ready`: it can be played. `failed`: the server could not process it, and `error` says why.
- Processing happens in the background, so while any video in the list is `processing` the component asks for the list again every 3 seconds. It does not do that for `uploading`: an upload that this page is doing ends with a new list anyway, and an abandoned one never changes.

## Files

### Create `frontend/src/Library.tsx`

Exports:

```ts
export const POLL_MILLISECONDS = 3000;

export default function Library(props: LibraryProps)
```

Props (an interface `LibraryProps`, not exported):

```ts
interface LibraryProps {
  list?: () => Promise<VideoPage>;
  upload?: (file: File, onProgress: (fraction: number) => void) => Promise<Video>;
}
```

`list` defaults to `listVideos`, `upload` defaults to `uploadVideo`.

**State** (four `useState` values):

| Name | Type | Starts as | Meaning |
|---|---|---|---|
| `page` | `VideoPage \| null` | `null` | The last list from the server. `null` until the first answer. |
| `loadError` | `string \| null` | `null` | Why the last request for the list failed, or `null`. |
| `uploads` | `UploadRow[]` | `[]` | One row per file this page is uploading or failed to upload. |
| `selectedId` | `string \| null` | `null` | The id of the video in the player, or `null`. |

```ts
interface UploadRow {
  key: number;        // unique within the page, so two files with the same name stay apart
  name: string;       // the file's name
  fraction: number;   // share of the file sent so far, 0 to 1
  error: string | null; // why the upload failed, or null while it is running
}
```

Keys come from a module-level counter that starts at 1 and goes up by one for every row.

**Loading the list.** A function `refresh` (made with `useCallback`, depending on `list`): call `list()`; on success set `page` to the result and `loadError` to `null`; if it throws, set `loadError` to the error's message and leave `page` as it is. "The error's message" here and below means: `error.message` when the thrown value is an `Error`, otherwise the text `unknown error`. Write that as a small helper function.

- Call `refresh` once when the component appears (a `useEffect` that depends on `refresh`).
- A second `useEffect`: work out whether any video in `page.items` has the status `processing` (false while `page` is `null`). When that is true, start `setInterval(refresh, POLL_MILLISECONDS)` and clear it in the effect's cleanup. When it is false, start nothing. The effect depends on that true-or-false value and on `refresh`, so the interval stops by itself when the last video leaves `processing`.

**Adding files.** The handler of the file input's `onChange`, in this order:

1. Take the chosen files as an array: `Array.from(event.target.files ?? [])`.
2. Set `event.target.value = ""`, so that choosing the same file again fires the handler again.
3. Make one `UploadRow` per file (`fraction` 0, `error` null) and add them all to the end of `uploads` at once.
4. For each file, one after the other and never two at the same time: `await upload(file, onProgress)`, where `onProgress` sets that row's `fraction`.
   - When it succeeds: remove that row from `uploads`, then `await refresh()`.
   - When it throws: set that row's `error` to the error's message, and go on with the next file. A failed row stays on the page.

Always update `uploads` with the function form (`setUploads((current) => ...)`), because several updates can follow each other quickly.

**What it shows**, from top to bottom. Texts and class names must be exactly these; the tests and the stylesheet depend on them.

1. A `<section>` around everything, starting with `<h2>Library</h2>`.
2. The upload control: `<label className="upload-button">` containing the text `Add videos` and `<input type="file" accept="video/*" multiple onChange={...} />`.
3. Only when `uploads` is not empty: `<ul className="upload-list">` with one `<li>` per row. A running row has `data-state="running"` and the text `NAME: PERCENT%`, where PERCENT is `Math.round(fraction * 100)`, for example `beach.mp4: 50%`. A failed row has `data-state="error"` and the text `NAME: upload failed: ERROR`, for example `beach.mp4: upload failed: storage is down`.
4. Only when a video is selected: the player. "Selected" means: `page` has a video whose `id` is `selectedId`, whose status is `ready` and whose `preview_url` is not null. It is `<div className="player">` with `<h3>` holding the file name, then `<video controls src={preview_url} poster={thumbnail_url ?? undefined} />`, then `<button type="button">Close</button>`, which sets `selectedId` to `null`.
5. Only when `loadError` is not null: `<p className="load-error">The library could not be loaded: ERROR</p>`.
6. Only when `page` is null and `loadError` is null: `<p>Loading...</p>`.
7. Only when `page` is not null and has no items: `<p>No videos yet. Add one to get started.</p>`.
8. Only when `page` has items: `<ul className="video-list">` with one `<li key={video.id} data-state={video.status}>` per video, in the order the server gave. Inside each `<li>`, in this order:
   - `<img src={thumbnail_url} alt="" />` when `thumbnail_url` is not null, otherwise `<span className="no-thumbnail" />`.
   - `<div className="video-text">` containing `<span className="video-name">` with the file name, `<span className="video-details">` with the details line (below), and, only when the state text (below) is not null, `<span className="video-state">` with the state text.
   - Only when the status is `ready`: `<button type="button" aria-label={"Play " + filename}>Play</button>`, which sets `selectedId` to this video's id.
9. Only when `page` is not null and `page.total` is greater than the number of items: `<p>Showing the newest N of TOTAL videos.</p>`, for example `Showing the newest 1 of 5 videos.`

**The details line** (a helper function that takes a `Video` and returns a string). Collect these pieces in this order, leaving out the ones that are not known, and join them with ` - ` (space, hyphen, space):

| Piece | Present when | Example |
|---|---|---|
| `formatDuration(duration_seconds)` | `duration_seconds` is not null | `0:03` |
| width, the letter `x`, height | both are not null | `640x360` |
| `formatSize(size_bytes)` | always | `321.7 KB` |
| the word `recorded`, a space, and the first ten characters of `recorded_at` (the date) | `recorded_at` is not null | `recorded 2026-07-14` |

Example with everything known: `0:03 - 640x360 - 321.7 KB - recorded 2026-07-14`. Example for a video that is still processing: `321.7 KB`.

**The state text** (a helper function that takes a `Video` and returns a string or null):

| Status | Text |
|---|---|
| `uploading` | `Upload not finished` |
| `processing` | `Processing...` |
| `failed` | `Failed: ERROR` with the video's `error`, or just `Failed` when `error` is null or empty |
| `ready` | null |

### Create `frontend/src/Library.test.tsx`
Exactly this content:

```tsx
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";

import Library from "./Library";
import type { Video, VideoPage } from "./videos";

/** A video as the API would return it, with the given fields changed. */
function video(changes: Partial<Video>): Video {
  return {
    id: "v1",
    filename: "beach.mp4",
    status: "ready",
    size_bytes: 329370,
    duration_seconds: 3,
    width: 640,
    height: 360,
    recorded_at: null,
    created_at: "2026-11-28T10:00:00Z",
    error: null,
    thumbnail_url: "/api/videos/v1/thumbnail",
    preview_url: "/api/videos/v1/preview",
    ...changes,
  };
}

function pageOf(...items: Video[]): VideoPage {
  return { items, total: items.length };
}

const PROCESSING = video({ id: "v2", filename: "hike.mov", status: "processing", duration_seconds: null, width: null, height: null, thumbnail_url: null, preview_url: null });

/** A promise that the test settles by hand, to stand in for a slow upload. */
function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

/** Choose files in the "Add videos" input, as a person would in the file dialog. */
function chooseFiles(...names: string[]): File[] {
  const files = names.map((name) => new File([new Uint8Array(8)], name, { type: "video/mp4" }));
  fireEvent.change(screen.getByLabelText("Add videos"), { target: { files } });
  return files;
}

describe("Library", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it("shows a waiting message before the first result", () => {
    render(<Library list={() => new Promise<VideoPage>(() => {})} />);
    expect(screen.getByRole("heading", { name: "Library" })).toBeTruthy();
    expect(screen.getByText("Loading...")).toBeTruthy();
  });

  it("says so when the library is empty", async () => {
    render(<Library list={async () => pageOf()} />);
    expect(await screen.findByText("No videos yet. Add one to get started.")).toBeTruthy();
    expect(screen.queryByText("Loading...")).toBeNull();
  });

  it("shows a ready video with its facts, its thumbnail and a play button", async () => {
    const { container } = render(<Library list={async () => pageOf(video({ recorded_at: "2026-07-14T09:30:00Z" }))} />);
    expect(await screen.findByText("beach.mp4")).toBeTruthy();
    expect(screen.getByText("0:03 - 640x360 - 321.7 KB - recorded 2026-07-14")).toBeTruthy();
    expect(container.querySelector("img")?.getAttribute("src")).toBe("/api/videos/v1/thumbnail");
    expect(screen.getByRole("button", { name: "Play beach.mp4" })).toBeTruthy();
  });

  it("shows what is known about a video that is not ready, without a play button", async () => {
    const failed = video({ id: "v3", filename: "notes.txt", status: "failed", error: "not a video file", duration_seconds: null, width: null, height: null, thumbnail_url: null, preview_url: null });
    const unfinished = video({ id: "v4", filename: "dive.mp4", status: "uploading", duration_seconds: null, width: null, height: null, thumbnail_url: null, preview_url: null });
    const { container } = render(<Library list={async () => pageOf(PROCESSING, failed, unfinished)} />);
    expect(await screen.findByText("hike.mov")).toBeTruthy();
    expect(screen.getByText("Processing...")).toBeTruthy();
    expect(screen.getByText("Failed: not a video file")).toBeTruthy();
    expect(screen.getByText("Upload not finished")).toBeTruthy();
    expect(screen.getAllByText("321.7 KB")).toHaveLength(3);
    expect(screen.queryByRole("button", { name: /^Play/ })).toBeNull();
    expect(container.querySelector("img")).toBeNull();
  });

  it("says how many videos are not shown", async () => {
    render(<Library list={async () => ({ items: [video({})], total: 5 })} />);
    expect(await screen.findByText("Showing the newest 1 of 5 videos.")).toBeTruthy();
  });

  it("shows why the library could not be loaded", async () => {
    render(<Library list={async () => { throw new Error("database is down"); }} />);
    expect(await screen.findByText("The library could not be loaded: database is down")).toBeTruthy();
    expect(screen.queryByText("Loading...")).toBeNull();
  });

  it("plays a ready video when its play button is pressed, and closes the player again", async () => {
    const { container } = render(<Library list={async () => pageOf(video({}))} />);
    fireEvent.click(await screen.findByRole("button", { name: "Play beach.mp4" }));
    const player = container.querySelector("video");
    expect(player?.getAttribute("src")).toBe("/api/videos/v1/preview");
    expect(player?.getAttribute("poster")).toBe("/api/videos/v1/thumbnail");
    expect(player?.hasAttribute("controls")).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Close" }));
    expect(container.querySelector("video")).toBeNull();
  });

  it("asks again every 3 seconds while a video is processing, and stops when none is", async () => {
    vi.useFakeTimers();
    const answers = [pageOf(PROCESSING), pageOf(PROCESSING), pageOf(video({ id: "v2", filename: "hike.mov" }))];
    const list = vi.fn(async () => answers.shift() ?? pageOf());
    render(<Library list={list} />);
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
    expect(screen.getByRole("button", { name: "Play hike.mov" })).toBeTruthy();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(9000);
    });
    expect(list).toHaveBeenCalledTimes(3);
  });

  it("does not ask again when nothing is processing", async () => {
    vi.useFakeTimers();
    const list = vi.fn(async () => pageOf(video({})));
    render(<Library list={list} />);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(9000);
    });
    expect(list).toHaveBeenCalledTimes(1);
  });

  it("uploads a chosen file, shows its progress, and loads the list again when it is done", async () => {
    const pending = deferred<Video>();
    let report: (fraction: number) => void = () => {};
    const upload = vi.fn((_file: File, onProgress: (fraction: number) => void) => {
      report = onProgress;
      return pending.promise;
    });
    const list = vi.fn(async () => pageOf());
    render(<Library list={list} upload={upload} />);
    await screen.findByText("No videos yet. Add one to get started.");
    const [file] = chooseFiles("beach.mp4");
    expect(await screen.findByText("beach.mp4: 0%")).toBeTruthy();
    expect(upload).toHaveBeenCalledTimes(1);
    expect(upload.mock.calls[0][0]).toBe(file);
    act(() => report(0.5));
    expect(screen.getByText("beach.mp4: 50%")).toBeTruthy();
    await act(async () => {
      pending.resolve(video({ status: "processing" }));
    });
    await waitFor(() => expect(list).toHaveBeenCalledTimes(2));
    expect(screen.queryByText(/^beach.mp4: /)).toBeNull();
  });

  it("keeps a failed upload on the page with the reason", async () => {
    const upload = vi.fn(async () => { throw new Error("storage is down"); });
    const list = vi.fn(async () => pageOf());
    render(<Library list={list} upload={upload} />);
    await screen.findByText("No videos yet. Add one to get started.");
    chooseFiles("beach.mp4");
    expect(await screen.findByText("beach.mp4: upload failed: storage is down")).toBeTruthy();
    expect(list).toHaveBeenCalledTimes(1);
  });

  it("uploads several chosen files one after the other", async () => {
    const first = deferred<Video>();
    const second = deferred<Video>();
    const upload = vi.fn((file: File) => (file.name === "one.mp4" ? first.promise : second.promise));
    render(<Library list={async () => pageOf()} upload={upload} />);
    await screen.findByText("No videos yet. Add one to get started.");
    chooseFiles("one.mp4", "two.mp4");
    expect(await screen.findByText("one.mp4: 0%")).toBeTruthy();
    expect(screen.getByText("two.mp4: 0%")).toBeTruthy();
    expect(upload).toHaveBeenCalledTimes(1);
    await act(async () => {
      first.reject(new Error("storage is down"));
    });
    await waitFor(() => expect(upload).toHaveBeenCalledTimes(2));
    expect(screen.getByText("one.mp4: upload failed: storage is down")).toBeTruthy();
    await act(async () => {
      second.resolve(video({ status: "processing" }));
    });
    await waitFor(() => expect(screen.queryByText(/^two.mp4: /)).toBeNull());
  });
});
```

### Change `frontend/src/styles.css`
Add this block at the end of the file, after one empty line. Do not change the rules that are already there.

```css
/* Library view (Library.tsx) */

.upload-button {
  display: block;
  font-weight: 600;
}

.upload-button input {
  display: block;
  margin-top: 0.5rem;
  font: inherit;
  font-weight: 400;
}

.upload-list,
.video-list {
  list-style: none;
  margin: 1rem 0;
  padding: 0;
}

.upload-list li {
  padding: 0.25rem 0;
}

/* Everything that reports a failure uses the same red as the status page. */
.upload-list li[data-state="error"],
.load-error,
.video-list li[data-state="failed"] .video-state {
  color: #cf222e;
}

.video-list li {
  display: flex;
  align-items: center;
  gap: 1rem;
  padding: 0.75rem 0;
  border-top: 1px solid color-mix(in srgb, currentColor 20%, transparent);
}

/* Thumbnails keep one shape whatever the video's own shape is, so the list stays even. */
.video-list img,
.no-thumbnail {
  flex: none;
  width: 8rem;
  aspect-ratio: 16 / 9;
  object-fit: cover;
  border-radius: 0.3rem;
  background: color-mix(in srgb, currentColor 10%, transparent);
}

.video-text {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.video-name {
  font-weight: 600;
  overflow-wrap: anywhere;
}

.video-details,
.video-state {
  font-size: 0.9rem;
}

.player video {
  display: block;
  width: 100%;
  max-height: 70vh;
  background: #000;
}

.player button {
  margin-top: 0.5rem;
}
```

## Constraints
- TypeScript 7 in strict mode, React 19, Vitest 5 with Testing Library. `describe`, `it`, `expect` and `vi` are globals in tests.
- No new dependencies. Do not change `frontend/package.json` or `frontend/package-lock.json`.
- Do not create or change any file other than the three named above and your report. In particular do not change `frontend/src/App.tsx`, `frontend/src/videos.ts` or `frontend/src/main.tsx`.
- No inline styles, no other class names than the ones named above.
- When you finish there must be no `frontend/node_modules` and no `frontend/dist` folder on the host.

## Settings
- runMinutes: 9
- reason: this machine has no dispatcher, so the supervisor starts the coder in the foreground, and its tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order.

- `docker compose build frontend-test`: exit code 0.
- `docker compose run --rm frontend-test`: exit code 0, and the output contains `49 passed`. (Before this task it reports `37 passed`.)
- `docker compose run --rm frontend-test npm run typecheck`: exit code 0.
- `git grep --no-index -c "video-list" -- frontend/src/styles.css`: prints `frontend/src/styles.css:` followed by a number that is at least 1, exit code 0.
