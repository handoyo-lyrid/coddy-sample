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
