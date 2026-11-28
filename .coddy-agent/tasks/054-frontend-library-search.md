# 054: The search in the library, opening a video at the time found

## Goal
The library shows the search over what was said (`Search`) under the "Add videos" button. When a person opens a match, the library opens that video's panel with its player at the time the words are said. Pressing a video's own Play button still opens it from the start.

## Context
- `frontend/src/Search.tsx` takes `onOpen(videoId, seconds)` and an optional `search` function (a fake in tests).
- `frontend/src/Library.tsx` keeps the id of the chosen video in `selectedId` and builds its panel with `renderPanel(video, close)`; tests pass a stand-in panel. This task adds a third argument, `startAt`: the time to start at, or null.
- A video element's position can only be set once the browser knows the video's length, so the panel sets it in the `loadedmetadata` event. The library gives the panel a key made of the video's id and the time, so a jump to another time opens a fresh panel whose player starts there (the clip editor's marks start fresh too, as when another video is opened).
- Only the files below change; their whole content is given, because the changes are spread over many small places. Compared with the files now: `Library.tsx` gets the `search` prop, the `startAt` state, the `Search` component and the key; `VideoPanel.tsx` gets the `startAt` prop and the `onLoadedMetadata` handler; each test file gets new tests at its end.

## Files

### Replace `frontend/src/Library.tsx`
The whole file must be exactly this content:

```tsx
// The library view: a person adds videos, sees each one with its state, plays the ready ones, and
// searches what was said in them. It talks to the backend only through the functions passed in as
// props, so the tests can pass fakes.

import { useCallback, useEffect, useState } from "react";
import type { ChangeEvent, ReactNode } from "react";

import Search from "./Search";
import VideoPanel from "./VideoPanel";
import type { SearchResults } from "./moments";
import { formatDuration, formatSize, listVideos, uploadVideo } from "./videos";
import type { Video, VideoPage } from "./videos";

/** How often the list is asked again while any video is still processing. */
export const POLL_MILLISECONDS = 3000;

/** The props of Library; the real functions from videos.ts are the defaults. */
interface LibraryProps {
  list?: () => Promise<VideoPage>;
  upload?: (file: File, onProgress: (fraction: number) => void) => Promise<Video>;
  /**
   * Builds the panel for the video a person chose to play. startAt is where its player starts, in
   * seconds, when a search opened it, and null otherwise. Tests pass a stand-in.
   */
  renderPanel?: (video: Video, close: () => void, startAt: number | null) => ReactNode;
  /** Runs a search over what was said; handed on to the search; tests pass a fake. */
  search?: (query: string) => Promise<SearchResults>;
}

/**
 * The real panel. The key makes React start a fresh panel, with fresh marks, for each video and for
 * each jump to a time found by a search, so the player starts where it was asked to.
 */
function defaultPanel(video: Video, close: () => void, startAt: number | null): ReactNode {
  const key = startAt === null ? video.id : `${video.id}@${startAt}`;
  return <VideoPanel key={key} video={video} onClose={close} startAt={startAt ?? undefined} />;
}

/** One file this page is uploading or failed to upload. */
interface UploadRow {
  key: number; // unique within the page, so two files with the same name stay apart
  name: string; // the file's name
  fraction: number; // share of the file sent so far, 0 to 1
  error: string | null; // why the upload failed, or null while it is running
}

// Keys come from a module-level counter so that two uploads with the same file name stay apart.
let nextUploadKeyValue = 0;

/** The next key for an upload row, counted up from 1. */
function nextUploadKey(): number {
  nextUploadKeyValue += 1;
  return nextUploadKeyValue;
}

/** The error's message: `error.message` when the thrown value is an Error, otherwise "unknown error". */
function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "unknown error";
}

/**
 * The details line for a video, e.g. "0:03 - 640x360 - 321.7 KB - recorded 2026-07-14".
 * Pieces that are not known are left out; the rest are joined with " - ".
 */
function detailsLine(video: Video): string {
  const pieces: string[] = [];
  if (video.duration_seconds !== null) pieces.push(formatDuration(video.duration_seconds));
  if (video.width !== null && video.height !== null) pieces.push(`${video.width}x${video.height}`);
  pieces.push(formatSize(video.size_bytes));
  if (video.recorded_at !== null) pieces.push(`recorded ${video.recorded_at.slice(0, 10)}`);
  return pieces.join(" - ");
}

/** The state text for a video, or null when it is ready to play. */
function stateText(video: Video): string | null {
  if (video.status === "uploading") return "Upload not finished";
  if (video.status === "processing") return "Processing...";
  if (video.status === "failed") return video.error ? `Failed: ${video.error}` : "Failed";
  return null;
}

/** The library: add videos, list them with their state, and play the ones that are ready. */
export default function Library(props: LibraryProps) {
  const { list = listVideos, upload = uploadVideo, renderPanel = defaultPanel, search } = props;
  const [page, setPage] = useState<VideoPage | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [uploads, setUploads] = useState<UploadRow[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [startAt, setStartAt] = useState<number | null>(null); // where the panel's player starts, when a search opened it

  const refresh = useCallback(async () => {
    try {
      const result = await list();
      setPage(result);
      setLoadError(null);
    } catch (error) {
      setLoadError(errorMessage(error));
    }
  }, [list]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  // Only `processing` videos change on their own, so only they buy a poll. An `uploading` row never
  // changes by itself: an upload this page is doing ends with a refresh below, and an abandoned one
  // never changes.
  const anyProcessing = page !== null && page.items.some((video) => video.status === "processing");

  useEffect(() => {
    if (!anyProcessing) return;
    const interval = setInterval(refresh, POLL_MILLISECONDS);
    return () => clearInterval(interval);
  }, [anyProcessing, refresh]);

  const onFilesChosen = async (event: ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(event.target.files ?? []);
    // Let choosing the same file again fire this handler again.
    event.target.value = "";
    const newUploads: Array<{ file: File; row: UploadRow }> = files.map((file) => ({
      file,
      row: { key: nextUploadKey(), name: file.name, fraction: 0, error: null },
    }));
    setUploads((current) => [...current, ...newUploads.map(({ row }) => row)]);
    // Upload one file at a time; a failed row stays on the page with its reason.
    for (const { file, row } of newUploads) {
      try {
        await upload(file, (fraction) => {
          setUploads((current) => current.map((item) => (item.key === row.key ? { ...item, fraction } : item)));
        });
        setUploads((current) => current.filter((item) => item.key !== row.key));
        await refresh();
      } catch (error) {
        setUploads((current) => current.map((item) => (item.key === row.key ? { ...item, error: errorMessage(error) } : item)));
      }
    }
  };

  const selected = page === null ? null : (page.items.find((video) => video.id === selectedId && video.status === "ready" && video.preview_url !== null) ?? null);

  return (
    <section>
      <h2>Library</h2>
      <label className="upload-button">
        Add videos
        <input type="file" accept="video/*" multiple onChange={onFilesChosen} />
      </label>
      <Search
        search={search}
        onOpen={(videoId, seconds) => {
          setSelectedId(videoId);
          setStartAt(seconds);
        }}
      />
      {uploads.length > 0 && (
        <ul className="upload-list">
          {uploads.map((row) => (
            <li key={row.key} data-state={row.error === null ? "running" : "error"}>
              {row.error === null ? `${row.name}: ${Math.round(row.fraction * 100)}%` : `${row.name}: upload failed: ${row.error}`}
            </li>
          ))}
        </ul>
      )}
      {selected !== null && renderPanel(selected, () => setSelectedId(null), startAt)}
      {loadError !== null && <p className="load-error">The library could not be loaded: {loadError}</p>}
      {page === null && loadError === null && <p>Loading...</p>}
      {page !== null && page.items.length === 0 && <p>No videos yet. Add one to get started.</p>}
      {page !== null && page.items.length > 0 && (
        <ul className="video-list">
          {page.items.map((video) => {
            const state = stateText(video);
            return (
              <li key={video.id} data-state={video.status}>
                {video.thumbnail_url !== null ? <img src={video.thumbnail_url} alt="" /> : <span className="no-thumbnail" />}
                <div className="video-text">
                  <span className="video-name">{video.filename}</span>
                  <span className="video-details">{detailsLine(video)}</span>
                  {state !== null && <span className="video-state">{state}</span>}
                </div>
                {video.status === "ready" && (
                  <button
                    type="button"
                    aria-label={"Play " + video.filename}
                    onClick={() => {
                      setSelectedId(video.id);
                      setStartAt(null);
                    }}
                  >
                    Play
                  </button>
                )}
              </li>
            );
          })}
        </ul>
      )}
      {page !== null && page.total > page.items.length && (
        <p>Showing the newest {page.items.length} of {page.total} videos.</p>
      )}
    </section>
  );
}
```

### Replace `frontend/src/Library.test.tsx`
The whole file must be exactly this content (one test added at the end):

```tsx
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
```

### Replace `frontend/src/VideoPanel.tsx`
The whole file must be exactly this content:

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
  /** Where the player starts, in seconds, when a search opened the panel; the start of the video otherwise. */
  startAt?: number;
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
  const { video, onClose, startAt, createClip, listClips, listMoments, startAnalysis, updateMoment, acceptMoment } = props;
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
      {/* A position can only be set once the browser knows the video's length, hence onLoadedMetadata. */}
      <video
        ref={player}
        controls
        src={video.preview_url ?? undefined}
        poster={video.thumbnail_url ?? undefined}
        onLoadedMetadata={(event) => {
          if (startAt !== undefined) event.currentTarget.currentTime = startAt;
        }}
      />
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
The whole file must be exactly this content (two tests added before the last one):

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
```

## Constraints
- TypeScript, React 19, Vitest with Testing Library. No new dependencies.
- Do not create or change any file other than the four named above and your report.
- Lines in the given files may be longer than 110 characters. Keep them as given.

## Settings
- runMinutes: 9
- reason: this machine has no dispatcher, so the supervisor starts the coder in the foreground, and its tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order.

- `docker compose build frontend-test`: exit code 0.
- `docker compose run --rm frontend-test`: exit code 0, and the output contains `139 passed`. (Before this task it reports `136 passed`.)
- `docker compose run --rm frontend-test npm run typecheck`: exit code 0.
- `docker compose build frontend`: exit code 0.
