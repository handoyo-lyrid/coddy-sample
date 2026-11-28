// Client for the videos API: the shape of a video, listing the library, uploading a file in parts,
// and small display helpers.

/** The status of a video in the library. */
export type VideoStatus = "uploading" | "processing" | "ready" | "failed";

/**
 * A video in the library.
 *
 * `recorded_at` and `created_at` are ISO 8601 strings.
 * `error` is only set when the status is `failed`.
 * `thumbnail_url` and `preview_url` are paths such as `/api/videos/{id}/thumbnail` and are only set
 * when the status is `ready`.
 */
export interface Video {
  id: string;
  filename: string;
  status: VideoStatus;
  size_bytes: number;
  duration_seconds: number | null;
  width: number | null;
  height: number | null;
  recorded_at: string | null;
  created_at: string;
  error: string | null;
  thumbnail_url: string | null;
  preview_url: string | null;
}

/** A page of videos from the library, newest first. */
export interface VideoPage {
  items: Video[];
  total: number;
}

/** How many videos one call asks for. The API allows at most 200. */
export const LIBRARY_PAGE_SIZE = 200;

/** How many times one part is sent before the upload gives up. */
export const MAX_PART_TRIES = 3;

/**
 * A failure of the videos API.
 *
 * `status` is the HTTP status code of the answer. `message` is the API's own words when it gave
 * any, otherwise a general message.
 */
export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

/**
 * Turn a failed answer into an ApiError.
 *
 * `response` is a response whose `ok` is false. The message is the API's own `detail` when the
 * body is JSON and carries one, otherwise `request failed with status N`.
 */
export async function errorFrom(response: Response): Promise<ApiError> {
  let message = `request failed with status ${response.status}`;
  try {
    const body: unknown = await response.json();
    if (typeof body === "object" && body !== null && !Array.isArray(body)) {
      const detail = (body as Record<string, unknown>).detail;
      if (typeof detail === "string") {
        message = detail;
      } else if (typeof detail === "object" && detail !== null && !Array.isArray(detail)) {
        const inner = (detail as Record<string, unknown>).message;
        if (typeof inner === "string") {
          message = inner;
        }
      }
    }
  } catch {
    // The body is not JSON (for example an error page from a proxy); keep the default message.
  }
  return new ApiError(response.status, message);
}

/**
 * List the library, newest first.
 *
 * Throws ApiError when the answer is not ok. It does not catch what fetchFn throws.
 */
export async function listVideos(fetchFn: typeof fetch = fetch): Promise<VideoPage> {
  const response = await fetchFn(`/api/videos?limit=${LIBRARY_PAGE_SIZE}`, { headers: { Accept: "application/json" } });
  if (!response.ok) throw await errorFrom(response);
  return (await response.json()) as VideoPage;
}

/**
 * Send one part of the file to the API.
 *
 * Retries up to MAX_PART_TRIES times when the server fails or cannot be reached, but throws at
 * once for a request the API rejected as wrong (any other non-ok status). Throws the last error
 * remembered when the tries run out. `videoId` is the id from the create call, `partNumber` starts
 * at 1, and `piece` is that part's bytes.
 */
async function sendPart(fetchFn: typeof fetch, videoId: string, partNumber: number, piece: Blob): Promise<void> {
  let lastError: unknown;
  for (let attempt = 1; attempt <= MAX_PART_TRIES; attempt++) {
    let response: Response;
    try {
      response = await fetchFn(`/api/videos/${videoId}/parts/${partNumber}`, {
        method: "PUT",
        headers: { "Content-Type": "application/octet-stream" },
        body: piece,
      });
    } catch (error) {
      // The server cannot be reached; remember it and try again.
      lastError = error;
      continue;
    }
    if (response.ok) return;
    const error = await errorFrom(response);
    if (response.status >= 500) {
      // The server failed; remember it and try again.
      lastError = error;
      continue;
    }
    // The request itself is wrong, so trying again cannot make it right.
    throw error;
  }
  throw lastError;
}

/**
 * Upload a file to the library, part by part.
 *
 * `onProgress` is called with 0 once the video exists and then with partNumber / part_count after
 * each part. `fetchFn` is passed in so tests can fake it. Throws when the file is empty or the API
 * rejects the video; when a part or the complete call fails, the unfinished upload is cancelled and
 * the original error is rethrown unchanged.
 */
export async function uploadVideo(
  file: File,
  onProgress: (fraction: number) => void = () => {},
  fetchFn: typeof fetch = fetch,
): Promise<Video> {
  if (file.size === 0) throw new Error("the file is empty");
  const created = await fetchFn("/api/videos", {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify({ filename: file.name, size_bytes: file.size, content_type: file.type || null }),
  });
  if (!created.ok) throw await errorFrom(created);
  const { video, part_size, part_count } = (await created.json()) as { video: Video; part_size: number; part_count: number };
  onProgress(0);
  try {
    for (let partNumber = 1; partNumber <= part_count; partNumber++) {
      await sendPart(fetchFn, video.id, partNumber, file.slice((partNumber - 1) * part_size, partNumber * part_size));
      onProgress(partNumber / part_count);
    }
    const complete = await fetchFn(`/api/videos/${video.id}/complete`, { method: "POST", headers: { Accept: "application/json" } });
    if (!complete.ok) throw await errorFrom(complete);
    return (await complete.json()) as Video;
  } catch (error) {
    // The upload is unfinished; cancel it, then throw the original error unchanged.
    try {
      await fetchFn(`/api/videos/${video.id}`, { method: "DELETE" });
    } catch {
      // The cancel request may fail for the same reason the original did; either way, ignore it.
    }
    throw error;
  }
}

/**
 * Format a duration as `m:ss` below one hour, or as `h:mm:ss` from one hour on.
 *
 * The fraction of a second is dropped, and a negative number counts as 0.
 */
export function formatDuration(seconds: number): string {
  const total = Math.max(0, Math.floor(seconds));
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const secs = total % 60;
  const two = (value: number) => String(value).padStart(2, "0");
  if (hours > 0) return `${hours}:${two(minutes)}:${two(secs)}`;
  return `${minutes}:${two(secs)}`;
}

/**
 * Format a size in bytes as whole bytes below 1024, or as one decimal with KB, MB or GB.
 *
 * There is no unit above GB: anything bigger is reported in GB.
 */
export function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  let value = bytes;
  let unit = "B";
  while (value >= 1024 && unit !== "GB") {
    value /= 1024;
    if (unit === "B") unit = "KB";
    else if (unit === "KB") unit = "MB";
    else unit = "GB";
  }
  return `${value.toFixed(1)} ${unit}`;
}
