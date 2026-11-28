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

  it("starts the player at the time it was opened at, once the video's length is known", async () => {
    const api = fakeApi();
    const { container } = render(
      <VideoPanel video={VIDEO} onClose={vi.fn()} startAt={12.5} createClip={api.createClip} listClips={api.listClips} listMoments={api.listMoments} />,
    );
    const player = container.querySelector("video") as HTMLVideoElement;
    let position = 0;
    Object.defineProperty(player, "currentTime", {
      configurable: true,
      get: () => position,
      set: (value: number) => {
        position = value;
      },
    });
    fireEvent.loadedMetadata(player);
    expect(position).toBe(12.5);
    await screen.findByText("No clips yet.");
  });

  it("leaves the player at the start when it was not opened at a time", async () => {
    const { container } = renderPanel();
    const player = container.querySelector("video") as HTMLVideoElement;
    const setter = vi.fn();
    Object.defineProperty(player, "currentTime", { configurable: true, get: () => 0, set: setter });
    fireEvent.loadedMetadata(player);
    expect(setter).not.toHaveBeenCalled();
    await screen.findByText("No clips yet.");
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
