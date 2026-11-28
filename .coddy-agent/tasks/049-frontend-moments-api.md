# 049: Frontend client for moments and search

## Goal
A new module `frontend/src/moments.ts` holds the shapes the backend returns for candidate moments and transcript search, and one function per request: list a video's moments, start its analysis, change a moment, accept a moment, search the transcripts. Nothing uses it yet; the components come in later tasks.

## Context
- The backend routes (decision 32 in `.coddy-agent/DECISIONS.md`):
  - `GET /api/videos/{id}/moments` returns `{"analysis_status", "analysis_error", "items"}`.
  - `POST /api/videos/{id}/analysis` queues an analysis and answers 202 (the body is not needed by the page).
  - `PATCH /api/moments/{id}` with any of `start_seconds`, `end_seconds`, `status` returns the moment.
  - `POST /api/moments/{id}/accept` with `name`, `start_seconds`, `end_seconds` returns `{"moment", "clip"}` with 201.
  - `GET /api/search?q=...&limit=...` returns `{"items", "total"}`.
- Follow `frontend/src/clips.ts` exactly in style: the fetch function is a parameter with `fetch` as the default, a non-ok answer is turned into an `ApiError` by `errorFrom` from `./videos`, and a comment above every exported name.
- The module is given complete below because the shapes must match the backend's to the letter.

## Files

### Create `frontend/src/moments.ts`
Exactly this content:

```typescript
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
```

### Create `frontend/src/moments.test.ts`
Exactly this content:

```typescript
import { acceptMoment, listMoments, scoreOutOf100, searchTranscripts, startAnalysis, updateMoment } from "./moments";
import type { Moment } from "./moments";
import { ApiError } from "./videos";

/** What the fake fetch remembers about one call. */
interface Call {
  method: string;
  url: string;
  /** The body when it was text, for example JSON. */
  text: string | null;
}

/** A stand-in for fetch that records every call and always gives the same answer. */
function fakeFetch(answer: () => Response): { fetchFn: typeof fetch; calls: Call[] } {
  const calls: Call[] = [];
  const fetchFn = (async (input: RequestInfo | URL, init?: RequestInit) => {
    const body = init?.body;
    calls.push({ method: init?.method ?? "GET", url: String(input), text: typeof body === "string" ? body : null });
    return answer();
  }) as typeof fetch;
  return { fetchFn, calls };
}

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status });
}

/** A moment as the API would return it, with the given fields changed. */
function moment(changes: Partial<Moment> = {}): Moment {
  return {
    id: "m1",
    video_id: "v1",
    rank: 1,
    score: 0.86,
    reason: "Loud: 30 dB louder than the rest of the video.",
    signals: [{ kind: "loud", start_seconds: 12, end_seconds: 16, strength: 1, detail: "Loud." }],
    suggested_start_seconds: 11,
    suggested_end_seconds: 17,
    start_seconds: 11,
    end_seconds: 17,
    status: "suggested",
    clip_id: null,
    updated_at: "2026-11-28T10:00:00Z",
    ...changes,
  };
}

describe("listMoments", () => {
  it("asks for the moments of one video", async () => {
    const answer = { analysis_status: "done", analysis_error: null, items: [moment()] };
    const { fetchFn, calls } = fakeFetch(() => json(answer));
    expect(await listMoments("a b", fetchFn)).toEqual(answer);
    expect(calls).toEqual([{ method: "GET", url: "/api/videos/a%20b/moments", text: null }]);
  });

  it("throws the API's words when the video is unknown", async () => {
    const { fetchFn } = fakeFetch(() => json({ detail: "video not found" }, 404));
    await expect(listMoments("v9", fetchFn)).rejects.toEqual(new ApiError(404, "video not found"));
  });
});

describe("startAnalysis", () => {
  it("posts to the video's analysis", async () => {
    const { fetchFn, calls } = fakeFetch(() => json({ id: "v1", analysis_status: "queued" }, 202));
    await startAnalysis("v1", fetchFn);
    expect(calls).toEqual([{ method: "POST", url: "/api/videos/v1/analysis", text: null }]);
  });

  it("throws when the analysis is already queued", async () => {
    const { fetchFn } = fakeFetch(() => json({ detail: "analysis is already queued" }, 409));
    await expect(startAnalysis("v1", fetchFn)).rejects.toEqual(new ApiError(409, "analysis is already queued"));
  });
});

describe("updateMoment", () => {
  it("sends only the fields that change", async () => {
    const dismissed = moment({ status: "dismissed" });
    const { fetchFn, calls } = fakeFetch(() => json(dismissed));
    expect(await updateMoment("m1", { status: "dismissed" }, fetchFn)).toEqual(dismissed);
    expect(calls).toEqual([{ method: "PATCH", url: "/api/moments/m1", text: '{"status":"dismissed"}' }]);
  });

  it("sends a new range", async () => {
    const { fetchFn, calls } = fakeFetch(() => json(moment({ start_seconds: 12.5, end_seconds: 16 })));
    await updateMoment("m1", { start_seconds: 12.5, end_seconds: 16 }, fetchFn);
    expect(JSON.parse(calls[0].text ?? "")).toEqual({ start_seconds: 12.5, end_seconds: 16 });
  });

  it("throws the API's words when the range does not fit", async () => {
    const { fetchFn } = fakeFetch(() => json({ detail: "a clip must be at least 0.5 seconds long" }, 422));
    await expect(updateMoment("m1", { start_seconds: 16.8 }, fetchFn)).rejects.toEqual(
      new ApiError(422, "a clip must be at least 0.5 seconds long"),
    );
  });
});

describe("acceptMoment", () => {
  it("sends the name and the range and returns the moment and its clip", async () => {
    const answer = { moment: moment({ status: "accepted", clip_id: "c1" }), clip: { id: "c1", name: "Cheering" } };
    const { fetchFn, calls } = fakeFetch(() => json(answer, 201));
    expect(await acceptMoment("m1", "Cheering", 11, 17, fetchFn)).toEqual(answer);
    expect(calls[0].method).toBe("POST");
    expect(calls[0].url).toBe("/api/moments/m1/accept");
    expect(JSON.parse(calls[0].text ?? "")).toEqual({ name: "Cheering", start_seconds: 11, end_seconds: 17 });
  });

  it("throws when the moment is already accepted", async () => {
    const { fetchFn } = fakeFetch(() => json({ detail: "moment is already accepted" }, 409));
    await expect(acceptMoment("m1", "Again", 11, 17, fetchFn)).rejects.toEqual(
      new ApiError(409, "moment is already accepted"),
    );
  });
});

describe("searchTranscripts", () => {
  it("asks for the best twenty matches of the query", async () => {
    const answer = { items: [], total: 0 };
    const { fetchFn, calls } = fakeFetch(() => json(answer));
    expect(await searchTranscripts('"happy birthday" & cake', fetchFn)).toEqual(answer);
    expect(calls).toEqual([
      { method: "GET", url: "/api/search?q=%22happy+birthday%22+%26+cake&limit=20", text: null },
    ]);
  });

  it("throws the API's words for an empty query", async () => {
    const { fetchFn } = fakeFetch(() => json({ detail: "query is empty" }, 422));
    await expect(searchTranscripts(" ", fetchFn)).rejects.toEqual(new ApiError(422, "query is empty"));
  });
});

describe("scoreOutOf100", () => {
  it("rounds the score to a whole number out of 100", () => {
    expect(scoreOutOf100(0.864)).toBe(86);
    expect(scoreOutOf100(0.865)).toBe(87);
    expect(scoreOutOf100(1)).toBe(100);
    expect(scoreOutOf100(0)).toBe(0);
  });
});
```

## Constraints
- TypeScript, React 19, Vitest. No new dependencies.
- Do not create or change any file other than the two named above and your report.
- Lines in the given files may be longer than 110 characters. Keep them as given.

## Settings
- runMinutes: 9
- reason: this machine has no dispatcher, so the supervisor starts the coder in the foreground, and its tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order.

- `docker compose build frontend-test`: exit code 0.
- `docker compose run --rm frontend-test`: exit code 0, and the output contains `104 passed`. (Before this task it reports `92 passed`.)
- `docker compose run --rm frontend-test npm run typecheck`: exit code 0.
