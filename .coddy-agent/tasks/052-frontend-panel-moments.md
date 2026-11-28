# 052: The candidate moments in the video panel

## Goal
The video panel shows the list of candidate moments (`MomentList`) between the player and the clip editor. When a person plays a moment, from its row or from the bar, the player moves to the moment's start and plays. When a person accepts a moment, the panel's clip list loads again, so the moment's clip shows up there with its export state.

## Context
- `frontend/src/MomentList.tsx` takes `videoId`, `durationSeconds`, `onPlay(seconds)`, `onAccepted(accepted)` and the four API functions `list`, `start`, `update`, `accept` (fakes in tests, the real ones from `moments.ts` by default).
- `frontend/src/VideoPanel.tsx` has the player (`ref={player}`), the editor and the clip list, and a counter `made` that makes the clip list load again whenever it changes. Accepting a moment makes a clip, so it counts like a clip made in the editor.
- `play()` on a video element returns a promise that a browser may refuse, for example before the person has touched the page; the person can still press play, so the refusal is ignored (comment given in the file below).
- The panel's existing tests render it with fakes for the clips API. With the moment list inside, they also pass fakes for the moments API, otherwise the list would call the real network in the tests. The test file is given complete below; its first five tests are the existing ones, unchanged except for the fakes.

## Files

### Replace `frontend/src/VideoPanel.tsx`
The whole file must be exactly this content. Compared with the file now, it adds the four moment props, the function `playFrom`, and the `MomentList` between the Close button and the editor; the file comment names the moments.

```tsx
// The panel for one video: the player, the moments the analysis suggests, the editor that cuts clips
// out of it, and the clips made so far.

import { useRef, useState } from "react";

import ClipEditor from "./ClipEditor";
import ClipList from "./ClipList";
import MomentList from "./MomentList";
import type { Clip, ClipPage, NewClip } from "./clips";
import type { AcceptedMoment, Moment, MomentChange, VideoMoments } from "./moments";
import type { Video } from "./videos";

/** The props of VideoPanel; the real functions from clips.ts and moments.ts are the defaults. */
interface VideoPanelProps {
  /** The video to show. It is ready, so it has a preview. */
  video: Video;
  /** Called when the person presses Close. */
  onClose: () => void;
  /** Sends a new clip to the API; handed on to the editor; tests pass a fake. */
  createClip?: (clip: NewClip) => Promise<Clip>;
  /** Fetches the video's clips; handed on to the list; tests pass a fake. */
  listClips?: (videoId: string) => Promise<ClipPage>;
  /** Fetches the video's moments; handed on to the moment list; tests pass a fake. */
  listMoments?: (videoId: string) => Promise<VideoMoments>;
  /** Starts the video's analysis; handed on to the moment list; tests pass a fake. */
  startAnalysis?: (videoId: string) => Promise<void>;
  /** Saves a change to a moment; handed on to the moment list; tests pass a fake. */
  updateMoment?: (momentId: string, change: MomentChange) => Promise<Moment>;
  /** Accepts a moment; handed on to the moment list; tests pass a fake. */
  acceptMoment?: (momentId: string, name: string, startSeconds: number, endSeconds: number) => Promise<AcceptedMoment>;
}

/**
 * The panel for one video. It plays the preview, not the original, on purpose: the preview has the
 * same length as the original, so a position in it is a position in the original, and clips are
 * cut from the original.
 */
export default function VideoPanel(props: VideoPanelProps) {
  const { video, onClose, createClip, listClips, listMoments, startAnalysis, updateMoment, acceptMoment } = props;
  const player = useRef<HTMLVideoElement>(null); // the editor asks the player where it is, and the ref is how the panel reaches the player
  const [made, setMade] = useState(0); // counts the clips made in this panel; the list loads again whenever it changes

  /** Move the player to a position in seconds and start playing there. */
  const playFrom = (seconds: number) => {
    const element = player.current;
    if (element === null) return;
    element.currentTime = seconds;
    // A browser may refuse to start playing on its own; the person can still press play, so the refusal is ignored.
    element.play()?.catch(() => {});
  };

  return (
    <div className="player">
      <h3>{video.filename}</h3>
      <video ref={player} controls src={video.preview_url ?? undefined} poster={video.thumbnail_url ?? undefined} />
      <button type="button" onClick={onClose}>
        Close
      </button>
      <MomentList
        videoId={video.id}
        durationSeconds={video.duration_seconds ?? 0}
        onPlay={playFrom}
        onAccepted={() => setMade((count) => count + 1)}
        list={listMoments}
        start={startAnalysis}
        update={updateMoment}
        accept={acceptMoment}
      />
      <ClipEditor
        video={video}
        getPosition={() => player.current?.currentTime ?? 0}
        onCreated={() => setMade((count) => count + 1)}
        create={createClip}
      />
      <ClipList videoId={video.id} reloadKey={made} list={listClips} />
    </div>
  );
}
```

### Replace `frontend/src/VideoPanel.test.tsx`
The whole file must be exactly this content (the fake API also fakes the moments API, and three tests are added at the end):

```tsx
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import VideoPanel from "./VideoPanel";
import type { Clip, ClipPage, NewClip } from "./clips";
import type { AcceptedMoment, Moment, VideoMoments } from "./moments";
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

/** The one moment the fake moments API knows: 0:12 to 0:18, suggested. */
const MOMENT: Moment = {
  id: "m1",
  video_id: "v1",
  rank: 1,
  score: 0.9,
  reason: "Loud: 30 dB louder than the rest of the video.",
  signals: [],
  suggested_start_seconds: 12,
  suggested_end_seconds: 18,
  start_seconds: 12,
  end_seconds: 18,
  status: "suggested",
  clip_id: null,
  updated_at: "2026-11-28T10:00:00Z",
};

/** A stand-in for the clips and moments API that remembers the clips it was asked to make. */
function fakeApi() {
  const clips: Clip[] = [];
  const createClip = vi.fn(async (asked: NewClip) => {
    const clip = made(asked);
    clips.unshift(clip);
    return clip;
  });
  const listClips = vi.fn(async (): Promise<ClipPage> => ({ items: [...clips], total: clips.length }));
  const listMoments = vi.fn(async (): Promise<VideoMoments> => ({ analysis_status: "done", analysis_error: null, items: [MOMENT] }));
  const startAnalysis = vi.fn(async () => {});
  const updateMoment = vi.fn(async (): Promise<Moment> => MOMENT);
  const acceptMoment = vi.fn(async (_id: string, name: string, start: number, end: number): Promise<AcceptedMoment> => {
    const clip = made({ video_id: "v1", name, start_seconds: start, end_seconds: end });
    clips.unshift(clip);
    return { moment: { ...MOMENT, status: "accepted", clip_id: clip.id }, clip };
  });
  return { createClip, listClips, listMoments, startAnalysis, updateMoment, acceptMoment };
}

function renderPanel(api = fakeApi()) {
  const onClose = vi.fn();
  const view = render(
    <VideoPanel
      video={VIDEO}
      onClose={onClose}
      createClip={api.createClip}
      listClips={api.listClips}
      listMoments={api.listMoments}
      startAnalysis={api.startAnalysis}
      updateMoment={api.updateMoment}
      acceptMoment={api.acceptMoment}
    />,
  );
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

  it("shows the moments of this video between the player and the editor", async () => {
    const { container, listMoments } = renderPanel();
    expect(await screen.findByText("#1 0:12.0 to 0:18.0")).toBeTruthy();
    expect(listMoments).toHaveBeenCalledWith("v1");
    const headings = [...container.querySelectorAll("h4")].map((heading) => heading.textContent);
    expect(headings).toEqual(["Suggested moments", "New clip", "Clips of this video"]);
  });

  it("plays a moment in the player from its start", async () => {
    const { container } = renderPanel();
    const player = container.querySelector("video") as HTMLVideoElement;
    let position = 0;
    Object.defineProperty(player, "currentTime", {
      configurable: true,
      get: () => position,
      set: (value: number) => {
        position = value;
      },
    });
    const play = vi.fn(async () => {});
    player.play = play;
    fireEvent.click(await screen.findByRole("button", { name: "Play moment 1" }));
    expect(position).toBe(12);
    expect(play).toHaveBeenCalledTimes(1);
  });

  it("loads the clips again after a moment was accepted, so its clip shows up", async () => {
    const { acceptMoment, listClips } = renderPanel();
    await screen.findByText("No clips yet.");
    fireEvent.change(await screen.findByLabelText("Clip name"), { target: { value: "Cheering" } });
    fireEvent.click(screen.getByRole("button", { name: "Accept and export" }));
    expect(await screen.findByRole("link", { name: "Download Cheering" })).toBeTruthy();
    expect(acceptMoment).toHaveBeenCalledWith("m1", "Cheering", 12, 18);
    await waitFor(() => expect(listClips).toHaveBeenCalledTimes(2));
  });
});
```

## Constraints
- TypeScript, React 19, Vitest with Testing Library. No new dependencies.
- Do not create or change any file other than the two named above and your report. In particular do not change `MomentList.tsx`, `MomentRow.tsx` or `Library.tsx`.
- Lines in the given code may be longer than 110 characters. Keep them as given.

## Settings
- runMinutes: 9
- reason: this machine has no dispatcher, so the supervisor starts the coder in the foreground, and its tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order.

- `docker compose build frontend-test`: exit code 0.
- `docker compose run --rm frontend-test`: exit code 0, and the output contains `129 passed`. (Before this task it reports `126 passed`.)
- `docker compose run --rm frontend-test npm run typecheck`: exit code 0.
- `docker compose build frontend`: exit code 0 (the page the app serves is built from the same files).
