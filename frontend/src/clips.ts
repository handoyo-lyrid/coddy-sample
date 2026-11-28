// Client for the clips API: the shape of a clip, listing the clips of one video, asking for a new
// clip, and small display helpers.

import { errorFrom } from "./videos";

/** The status of a clip: it is being exported, it is ready, or the export failed. */
export type ClipStatus = "processing" | "ready" | "failed";

/**
 * A clip marked in a video: a name, a start and an end in seconds, and what the export made of it.
 *
 * `start_seconds` and `end_seconds` are positions in the video the clip was cut from.
 * `duration_seconds`, `width`, `height` and `size_bytes` describe the exported file and are null
 * until the clip is ready. `error` is only set when the status is `failed`. `file_url` is a path
 * such as `/api/clips/{id}/file` and is only set when the status is `ready`.
 */
export interface Clip {
  id: string;
  video_id: string;
  name: string;
  start_seconds: number;
  end_seconds: number;
  status: ClipStatus;
  duration_seconds: number | null;
  width: number | null;
  height: number | null;
  size_bytes: number | null;
  error: string | null;
  created_at: string;
  file_url: string | null;
}

/** A page of clips of one video, newest first. */
export interface ClipPage {
  items: Clip[];
  total: number;
}

/** What a person asked for when a new clip is made: which video, what to call the clip, and where it starts and ends. */
export interface NewClip {
  video_id: string;
  name: string;
  start_seconds: number;
  end_seconds: number;
}

/** How many clips one call asks for. The API allows at most 200. */
export const CLIP_PAGE_SIZE = 200;

/**
 * List the clips of one video, newest first.
 *
 * Throws ApiError when the answer is not ok. It does not catch what fetchFn throws.
 */
export async function listClips(videoId: string, fetchFn: typeof fetch = fetch): Promise<ClipPage> {
  const response = await fetchFn(`/api/clips?video_id=${encodeURIComponent(videoId)}&limit=${CLIP_PAGE_SIZE}`, {
    headers: { Accept: "application/json" },
  });
  if (!response.ok) throw await errorFrom(response);
  return (await response.json()) as ClipPage;
}

/**
 * Ask the API to cut a clip from a video.
 *
 * Throws ApiError when the answer is not ok. It does not catch what fetchFn throws.
 */
export async function createClip(clip: NewClip, fetchFn: typeof fetch = fetch): Promise<Clip> {
  const response = await fetchFn("/api/clips", {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify(clip),
  });
  if (!response.ok) throw await errorFrom(response);
  return (await response.json()) as Clip;
}

/**
 * Return the address of the clip's file so a browser downloads it, or null when it has no file yet.
 *
 * The `download` flag makes a browser save the file instead of playing it.
 */
export function clipDownloadUrl(clip: Clip): string | null {
  if (clip.file_url === null) return null;
  return `${clip.file_url}?download=true`;
}

/**
 * Format a position in a video as `m:ss.t` below one hour, or as `h:mm:ss.t` from one hour on.
 *
 * The position is rounded to a tenth of a second, and a negative number counts as 0. The arithmetic
 * is done in whole tenths, so a rounding that reaches the next minute cannot show 60 seconds.
 */
export function formatPosition(seconds: number): string {
  const tenths = Math.max(0, Math.round(seconds * 10));
  const hours = Math.floor(tenths / 36000);
  const minutes = Math.floor((tenths % 36000) / 600);
  const secondsPart = ((tenths % 600) / 10).toFixed(1).padStart(4, "0");
  if (hours > 0) return `${hours}:${String(minutes).padStart(2, "0")}:${secondsPart}`;
  return `${minutes}:${secondsPart}`;
}
