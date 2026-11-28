// Client for the moments API and the transcript search: the shapes the backend returns, and one
// function per request. Every function takes the fetch function as a parameter, so tests pass a fake.

import type { Clip } from "./clips";
import { errorFrom } from "./videos";

/** Where the analysis of a video stands: never analysed (null), waiting or running, done, or failed. */
export type AnalysisStatus = "queued" | "done" | "failed";

/** What a person decided about a moment: nothing yet, accepted (a clip was made), or dismissed. */
export type MomentStatus = "suggested" | "accepted" | "dismissed";

/** One event a moment was built from: its kind, where it is in the video, how much it counts, and its sentence. */
export interface Signal {
  kind: "loud" | "crowd" | "speech" | "scene";
  start_seconds: number;
  end_seconds: number;
  strength: number;
  detail: string;
}

/**
 * A candidate moment the analysis proposed.
 *
 * `rank` is 1 for the best moment of its video and `score` is from 0 to 1. `suggested_start_seconds`
 * and `suggested_end_seconds` are what the analysis proposed; `start_seconds` and `end_seconds` are
 * the range as the person adjusted it. `clip_id` is set once the moment is accepted.
 */
export interface Moment {
  id: string;
  video_id: string;
  rank: number;
  score: number;
  reason: string;
  signals: Signal[];
  suggested_start_seconds: number;
  suggested_end_seconds: number;
  start_seconds: number;
  end_seconds: number;
  status: MomentStatus;
  clip_id: string | null;
  updated_at: string;
}

/** The state of a video's analysis and its moments, best first, dismissed ones included. */
export interface VideoMoments {
  analysis_status: AnalysisStatus | null;
  analysis_error: string | null;
  items: Moment[];
}

/** A change to a moment; every field may be left out. `status` dismisses a moment or restores it. */
export interface MomentChange {
  start_seconds?: number;
  end_seconds?: number;
  status?: "suggested" | "dismissed";
}

/** The answer to accepting a moment: the moment as it is now, and the clip that was made. */
export interface AcceptedMoment {
  moment: Moment;
  clip: Clip;
}

/** One piece of speech that matches a search: the video, its file name, where it is said, and the words. */
export interface SearchHit {
  video_id: string;
  filename: string;
  start_seconds: number;
  end_seconds: number;
  text: string;
}

/** The best matches of a search, and how many pieces of speech match in all. */
export interface SearchResults {
  items: SearchHit[];
  total: number;
}

/** How many matches one search asks for. The API allows at most 100. */
export const SEARCH_LIMIT = 20;

/** The headers of a request that sends JSON and expects JSON back. */
const JSON_HEADERS = { "Content-Type": "application/json", Accept: "application/json" };

/**
 * Get the state of a video's analysis and its moments.
 *
 * Throws ApiError when the answer is not ok. It does not catch what fetchFn throws.
 */
export async function listMoments(videoId: string, fetchFn: typeof fetch = fetch): Promise<VideoMoments> {
  const response = await fetchFn(`/api/videos/${encodeURIComponent(videoId)}/moments`, {
    headers: { Accept: "application/json" },
  });
  if (!response.ok) throw await errorFrom(response);
  return (await response.json()) as VideoMoments;
}

/**
 * Ask the backend to analyse a video that was never analysed, or whose analysis failed.
 *
 * Throws ApiError when the answer is not ok, for example 409 when the analysis is already queued.
 * It does not catch what fetchFn throws.
 */
export async function startAnalysis(videoId: string, fetchFn: typeof fetch = fetch): Promise<void> {
  const response = await fetchFn(`/api/videos/${encodeURIComponent(videoId)}/analysis`, {
    method: "POST",
    headers: { Accept: "application/json" },
  });
  if (!response.ok) throw await errorFrom(response);
}

/**
 * Save a change to a moment: new start or end, a dismissal, or a restore.
 *
 * Throws ApiError when the answer is not ok, for example 422 when the range does not fit.
 * It does not catch what fetchFn throws.
 */
export async function updateMoment(momentId: string, change: MomentChange, fetchFn: typeof fetch = fetch): Promise<Moment> {
  const response = await fetchFn(`/api/moments/${encodeURIComponent(momentId)}`, {
    method: "PATCH",
    headers: JSON_HEADERS,
    body: JSON.stringify(change),
  });
  if (!response.ok) throw await errorFrom(response);
  return (await response.json()) as Moment;
}

/**
 * Accept a moment: the backend makes a clip with this name over the given range and exports it.
 *
 * Throws ApiError when the answer is not ok. It does not catch what fetchFn throws.
 */
export async function acceptMoment(
  momentId: string,
  name: string,
  startSeconds: number,
  endSeconds: number,
  fetchFn: typeof fetch = fetch,
): Promise<AcceptedMoment> {
  const response = await fetchFn(`/api/moments/${encodeURIComponent(momentId)}/accept`, {
    method: "POST",
    headers: JSON_HEADERS,
    body: JSON.stringify({ name, start_seconds: startSeconds, end_seconds: endSeconds }),
  });
  if (!response.ok) throw await errorFrom(response);
  return (await response.json()) as AcceptedMoment;
}

/**
 * Search what was said in the videos, best match first.
 *
 * Throws ApiError when the answer is not ok. It does not catch what fetchFn throws.
 */
export async function searchTranscripts(query: string, fetchFn: typeof fetch = fetch): Promise<SearchResults> {
  const params = new URLSearchParams({ q: query, limit: String(SEARCH_LIMIT) });
  const response = await fetchFn(`/api/search?${params.toString()}`, { headers: { Accept: "application/json" } });
  if (!response.ok) throw await errorFrom(response);
  return (await response.json()) as SearchResults;
}

/** A moment's score as a whole number out of 100, for showing to a person. */
export function scoreOutOf100(score: number): number {
  return Math.round(score * 100);
}
