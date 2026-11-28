import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";

import Library from "./Library";
import type { SearchResults } from "./moments";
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

  it("opens the video a search found at the time the words are said, and from the start after Play", async () => {
    const panel = (shown: Video, _close: () => void, startAt: number | null) => <p>panel of {shown.filename} from {String(startAt)}</p>;
    const search = vi.fn(async (): Promise<SearchResults> => ({
      items: [{ video_id: "v1", filename: "beach.mp4", start_seconds: 2.5, end_seconds: 3, text: "Look at the dolphins!" }],
      total: 1,
    }));
    render(<Library list={async () => pageOf(video({}))} renderPanel={panel} search={search} />);
    expect(await screen.findByText("beach.mp4")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Search what was said"), { target: { value: "dolphins" } });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    fireEvent.click(await screen.findByRole("button", { name: "Open beach.mp4 at 0:02.5" }));
    expect(screen.getByText("panel of beach.mp4 from 2.5")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Play beach.mp4" }));
    expect(screen.getByText("panel of beach.mp4 from null")).toBeTruthy();
  });
});
