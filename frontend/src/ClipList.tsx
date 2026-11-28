// The clips of one video: the state of each export, and a download link for the ready ones.
// It talks to the backend only through the list function passed in as a prop, so the tests can pass a fake.

import { useCallback, useEffect, useState } from "react";

import { clipDownloadUrl, formatPosition, listClips } from "./clips";
import type { Clip, ClipPage } from "./clips";
import { formatSize } from "./videos";

/** How often the list is asked again while any clip is exporting. */
export const POLL_MILLISECONDS = 3000;

/** The props of ClipList; the real listClips from clips.ts is the default. */
interface ClipListProps {
  /** The video whose clips are shown. */
  videoId: string;
  /** The page changes this number when the list should be loaded again, for example after a new clip. Defaults to 0. */
  reloadKey?: number;
  /** Fetches the clips; defaults to listClips. */
  list?: (videoId: string) => Promise<ClipPage>;
}

/** The error's message: `error.message` when the thrown value is an Error, otherwise "unknown error". */
function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "unknown error";
}

/** The details line for a clip: the start and end positions, and the size when the clip has a file. */
function detailsLine(clip: Clip): string {
  const line = `${formatPosition(clip.start_seconds)} to ${formatPosition(clip.end_seconds)}`;
  if (clip.size_bytes === null) return line;
  return `${line} - ${formatSize(clip.size_bytes)}`;
}

/** The state text for a clip: what the export is doing, or null when the clip is ready. */
function stateText(clip: Clip): string | null {
  if (clip.status === "processing") return "Exporting...";
  if (clip.status === "failed") return clip.error ? `Failed: ${clip.error}` : "Failed";
  return null;
}

/** The clips of one video: the state of each export, and a download link for each ready clip. */
export default function ClipList(props: ClipListProps) {
  const { videoId, reloadKey = 0, list = listClips } = props;
  const [page, setPage] = useState<ClipPage | null>(null); // the last list from the server
  const [loadError, setLoadError] = useState<string | null>(null); // why the last request failed

  const refresh = useCallback(async () => {
    try {
      const result = await list(videoId);
      setPage(result);
      setLoadError(null);
    } catch (error) {
      setLoadError(errorMessage(error));
    }
  }, [list, videoId]);

  // reloadKey is not used inside the effect; it is in the dependency list so that a new value runs the effect again.
  useEffect(() => {
    refresh();
  }, [refresh, reloadKey]);

  // Only `processing` clips change on their own, so only they buy a poll.
  const anyProcessing = page !== null && page.items.some((clip) => clip.status === "processing");

  useEffect(() => {
    if (!anyProcessing) return;
    const interval = setInterval(refresh, POLL_MILLISECONDS);
    return () => clearInterval(interval);
  }, [anyProcessing, refresh]);

  return (
    <section className="clip-list">
      <h4>Clips of this video</h4>
      {loadError !== null && <p className="load-error">The clips could not be loaded: {loadError}</p>}
      {page === null && loadError === null && <p>Loading...</p>}
      {page !== null && page.items.length === 0 && <p>No clips yet.</p>}
      {page !== null && page.items.length > 0 && (
        <ul>
          {page.items.map((clip) => {
            const state = stateText(clip);
            const downloadUrl = clipDownloadUrl(clip);
            return (
              <li key={clip.id} data-state={clip.status}>
                <span className="clip-title">{clip.name}</span>
                <span className="clip-details">{detailsLine(clip)}</span>
                {state !== null && <span className="clip-state">{state}</span>}
                {clip.status === "ready" && downloadUrl !== null && (
                  <a href={downloadUrl} download aria-label={"Download " + clip.name}>Download</a>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
