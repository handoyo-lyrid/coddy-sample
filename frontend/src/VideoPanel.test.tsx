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
