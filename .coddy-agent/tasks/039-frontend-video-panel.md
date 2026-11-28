# 039: Video panel with clip editor and clip list

## Goal
When a person presses Play on a video in the library, the page shows a panel for that video: the player, under it the clip editor, under that the clips made from this video. Until now Play shows only the player, and the editor and the list from the last two tasks are not on the page at all. This task adds the panel as a component of its own and makes the library use it.

## Context
- `frontend/src/ClipEditor.tsx` and `frontend/src/ClipList.tsx` exist and are not changed. Read their props first. The editor needs a function that says where the player is (`getPosition`) and reports each new clip through `onCreated`. The list loads again whenever the number in its `reloadKey` prop changes.
- The panel connects the three parts. It holds a reference to the `<video>` element and gives the editor `() => player.current?.currentTime ?? 0`. It counts the clips made in it, and passes that count to the list as `reloadKey`, so a new clip shows up in the list at once.
- The player shows the preview, not the original. That is on purpose and is fine for cutting: the preview has the same length as the original, so a position in it is a position in the original, and clips are cut from the original.
- `frontend/src/Library.tsx` today builds the player markup itself. It will get the panel through a prop, `renderPanel`, whose default builds a real `VideoPanel`. The library's own tests pass a simple stand-in, so they need no clips API. `frontend/src/App.tsx` uses the same idea for its two views.
- The panel's own two API functions come in as optional props and are handed on to the editor and the list, which have the real functions as defaults. Passing `undefined` on is fine: a prop that is `undefined` falls back to its default.

## Files

### Create `frontend/src/VideoPanel.tsx`

A `//` comment at the top: the panel for one video: the player, the editor that cuts clips out of it, and the clips made so far.

Imports: `useRef` and `useState` from `"react"`; `ClipEditor` from `"./ClipEditor"`; `ClipList` from `"./ClipList"`; the types `Clip`, `ClipPage`, `NewClip` from `"./clips"`; the type `Video` from `"./videos"`.

Props (an interface `VideoPanelProps`, not exported; give every field a comment):

```ts
interface VideoPanelProps {
  video: Video;
  onClose: () => void;
  createClip?: (clip: NewClip) => Promise<Clip>;
  listClips?: (videoId: string) => Promise<ClipPage>;
}
```

- `video`: the video to show. It is ready, so it has a preview.
- `onClose`: called when the person presses Close.
- `createClip`: sends a new clip to the API; handed on to the editor; tests pass a fake.
- `listClips`: fetches the video's clips; handed on to the list; tests pass a fake.

The component, as the default export: `export default function VideoPanel({ video, onClose, createClip, listClips }: VideoPanelProps)`. Its doc comment says that it plays the preview and why that is fine for cutting (see Context).

Inside:

- `const player = useRef<HTMLVideoElement>(null);` with a comment: the editor asks the player where it is, and the ref is how the panel reaches the player.
- `const [made, setMade] = useState(0);` with a comment: counts the clips made in this panel; the list loads again whenever it changes.

What it returns, in exactly this structure:

```tsx
<div className="player">
  <h3>{video.filename}</h3>
  <video ref={player} controls src={video.preview_url ?? undefined} poster={video.thumbnail_url ?? undefined} />
  <button type="button" onClick={onClose}>
    Close
  </button>
  <ClipEditor
    video={video}
    getPosition={() => player.current?.currentTime ?? 0}
    onCreated={() => setMade((count) => count + 1)}
    create={createClip}
  />
  <ClipList videoId={video.id} reloadKey={made} list={listClips} />
</div>
```

### Create `frontend/src/VideoPanel.test.tsx`
Exactly this content:

```tsx
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import VideoPanel from "./VideoPanel";
import type { Clip, ClipPage, NewClip } from "./clips";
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
    status: "ready",
    duration_seconds: asked.end_seconds - asked.start_seconds,
    width: 640,
    height: 360,
    size_bytes: 2048,
    error: null,
    created_at: "2026-11-28T10:05:00Z",
    file_url: "/api/clips/c1/file",
  };
}

/** A stand-in for the clips API that remembers the clips it was asked to make. */
function fakeApi() {
  const clips: Clip[] = [];
  const createClip = vi.fn(async (asked: NewClip) => {
    const clip = made(asked);
    clips.unshift(clip);
    return clip;
  });
  const listClips = vi.fn(async (): Promise<ClipPage> => ({ items: [...clips], total: clips.length }));
  return { createClip, listClips };
}

function renderPanel(api = fakeApi()) {
  const onClose = vi.fn();
  const view = render(<VideoPanel video={VIDEO} onClose={onClose} createClip={api.createClip} listClips={api.listClips} />);
  return { ...view, ...api, onClose };
}

describe("VideoPanel", () => {
  it("plays the preview of the video under its name", async () => {
    const { container } = renderPanel();
    expect(screen.getByRole("heading", { name: "beach.mp4" })).toBeTruthy();
    const player = container.querySelector("video");
    expect(player?.getAttribute("src")).toBe("/api/videos/v1/preview");
    expect(player?.getAttribute("poster")).toBe("/api/videos/v1/thumbnail");
    expect(player?.hasAttribute("controls")).toBe(true);
    await screen.findByText("No clips yet.");
  });

  it("tells the library when Close is pressed", async () => {
    const { onClose } = renderPanel();
    await screen.findByText("No clips yet.");
    fireEvent.click(screen.getByRole("button", { name: "Close" }));
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("shows the editor and the clips of this video", async () => {
    const { listClips } = renderPanel();
    expect(screen.getByRole("heading", { name: "New clip" })).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Clips of this video" })).toBeTruthy();
    await screen.findByText("No clips yet.");
    expect(listClips).toHaveBeenCalledWith("v1");
  });

  it("gives the editor the position of the player", async () => {
    const { container } = renderPanel();
    await screen.findByText("No clips yet.");
    const player = container.querySelector("video") as HTMLVideoElement;
    Object.defineProperty(player, "currentTime", { value: 12.34, configurable: true });
    fireEvent.click(screen.getByRole("button", { name: "Set start" }));
    expect(screen.getByText("0:12.3 to 0:30.0 (17.7 seconds)")).toBeTruthy();
  });

  it("loads the list again after a clip was made, so the new clip shows up", async () => {
    const { createClip, listClips } = renderPanel();
    await screen.findByText("No clips yet.");
    expect(listClips).toHaveBeenCalledTimes(1);
    fireEvent.change(screen.getByLabelText("Name"), { target: { value: "First steps" } });
    fireEvent.click(screen.getByRole("button", { name: "Export clip" }));
    expect(await screen.findByRole("link", { name: "Download First steps" })).toBeTruthy();
    expect(createClip).toHaveBeenCalledWith({ video_id: "v1", name: "First steps", start_seconds: 0, end_seconds: 30 });
    await waitFor(() => expect(listClips).toHaveBeenCalledTimes(2));
    expect(screen.queryByText("No clips yet.")).toBeNull();
  });
});
```

### Change `frontend/src/Library.tsx`
Five changes. Everything else in the file stays as it is.

1. The import `import type { ChangeEvent } from "react";` becomes `import type { ChangeEvent, ReactNode } from "react";`.
2. Add the import `import VideoPanel from "./VideoPanel";` on the line above the import from `"./videos"`.
3. The interface `LibraryProps` gets a third field, with its comment:

   ```ts
     /** Builds the panel for the video a person chose to play. Tests pass a stand-in. */
     renderPanel?: (video: Video, close: () => void) => ReactNode;
   ```

4. Directly after the interface `LibraryProps`, add this function:

   ```tsx
   /** The real panel. The key makes React start a fresh panel, with fresh marks, for each video. */
   function defaultPanel(video: Video, close: () => void): ReactNode {
     return <VideoPanel key={video.id} video={video} onClose={close} />;
   }
   ```

   and in the component, the line that takes the props apart also takes `renderPanel = defaultPanel`. It becomes: `const { list = listVideos, upload = uploadVideo, renderPanel = defaultPanel } = props;`

5. In what the component returns, the whole block that starts with `{selected !== null && (` and contains `<div className="player">` (seven lines, down to its closing `)}`) is replaced by this one line:

   ```tsx
         {selected !== null && renderPanel(selected, () => setSelectedId(null))}
   ```

   How `selected` is worked out does not change.

### Change `frontend/src/Library.test.tsx`
One test is replaced, because the player is no longer the library's own markup. Change nothing else in the file.

Remove the whole test that starts with this line:

```tsx
  it("plays a ready video when its play button is pressed, and closes the player again", async () => {
```

and put this test in its place:

```tsx
  it("opens the panel of a ready video when its play button is pressed, and closes it again", async () => {
    const panel = (shown: Video, close: () => void) => (
      <div>
        <p>panel of {shown.filename}</p>
        <button type="button" onClick={close}>
          Close
        </button>
      </div>
    );
    render(<Library list={async () => pageOf(video({}))} renderPanel={panel} />);
    expect(await screen.findByText("beach.mp4")).toBeTruthy();
    expect(screen.queryByText("panel of beach.mp4")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Play beach.mp4" }));
    expect(screen.getByText("panel of beach.mp4")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Close" }));
    expect(screen.queryByText("panel of beach.mp4")).toBeNull();
  });
```

## Constraints
- TypeScript 7 in strict mode, React 19, Vitest 5 with Testing Library. `describe`, `it`, `expect` and `vi` are globals in tests.
- No new dependencies. Do not change `frontend/package.json` or `frontend/package-lock.json`.
- Do not create or change any file other than the four named above and your report. In particular do not change `frontend/src/ClipEditor.tsx`, `frontend/src/ClipList.tsx`, `frontend/src/App.tsx` or `frontend/src/styles.css`.
- No inline styles and no new class names.
- A comment may only give a reason that this spec gives. Do not invent reasons.
- When you finish there must be no `frontend/node_modules` and no `frontend/dist` folder on the host.

## Settings
- runMinutes: 9
- reason: this machine has no dispatcher, so the supervisor starts the coder in the foreground, and its tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order.

- `docker compose build frontend-test`: exit code 0.
- `docker compose run --rm frontend-test`: exit code 0, and the output contains `92 passed`. (Before this task it reports `87 passed`.)
- `docker compose run --rm frontend-test npm run typecheck`: exit code 0.
- `docker compose build frontend`: exit code 0. This builds the page the way it is served. It does not restart anything.
- `git grep --no-index -c "<video controls" -- frontend/src/Library.tsx`: prints nothing, exit code 1. The player now lives in `VideoPanel.tsx`.
