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
