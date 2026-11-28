# 034: Frontend client for the clips API

## Goal
A TypeScript module, `frontend/src/clips.ts`, that the page will use to work with clips: the shape of a clip, a function that lists the clips of one video, a function that asks for a new clip, and two small helpers. This task adds the module and its tests. It changes nothing a person can see yet.

## Context
- A clip is a piece of a video that a person marked: a name, a start and an end in seconds. The backend makes the file for it in the background, so a new clip has the status `processing` and becomes `ready` (or `failed`) a little later.
- The backend routes this module uses:

  | Request | Success answer |
  |---|---|
  | `GET /api/clips?video_id={id}&limit=200` | 200, `{"items": [clip, ...], "total": 2}`, newest first (200 is the largest `limit` allowed) |
  | `POST /api/clips` with JSON `{"video_id": "...", "name": "First steps", "start_seconds": 10, "end_seconds": 20}` | 201, the new clip |

- A clip in these answers is a JSON object with exactly the fields of the `Clip` interface below.
- An error answer has a JSON body `{"detail": ...}`, as for videos. `frontend/src/videos.ts` already has a helper `errorFrom(response)` that turns such an answer into an `ApiError`. This task exports it so that `clips.ts` can use the same one.
- Imitate `frontend/src/videos.ts` for everything about style: the fetch function comes in as the last parameter with `fetch` as its default, and everything exported has a `/** ... */` comment.

## Files

### Change `frontend/src/videos.ts`
One word: the helper `async function errorFrom(response: Response): Promise<ApiError>` becomes `export async function errorFrom(response: Response): Promise<ApiError>`. Change nothing else in the file.

### Create `frontend/src/clips.ts`
The module exports exactly these names: `ClipStatus`, `Clip`, `ClipPage`, `NewClip`, `CLIP_PAGE_SIZE`, `listClips`, `createClip`, `clipDownloadUrl`, `formatPosition`. It imports `errorFrom` from `./videos`. Document the file and everything in it the way the coder guide's "Documentation style" says for TypeScript.

Types and the constant, exactly:

```ts
export type ClipStatus = "processing" | "ready" | "failed";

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

export interface ClipPage {
  items: Clip[];
  total: number;
}

export interface NewClip {
  video_id: string;
  name: string;
  start_seconds: number;
  end_seconds: number;
}

export const CLIP_PAGE_SIZE = 200;
```

In the comments say: `start_seconds` and `end_seconds` are positions in the video the clip was cut from; `duration_seconds`, `width`, `height` and `size_bytes` describe the exported file and are null until the clip is ready; `error` is only set when the status is `failed`; `file_url` is a path such as `/api/clips/{id}/file` and is only set when the status is `ready`.

`listClips`:

```ts
export async function listClips(videoId: string, fetchFn: typeof fetch = fetch): Promise<ClipPage>
```

- Calls `fetchFn` with the URL `/api/clips?video_id=` + `encodeURIComponent(videoId)` + `&limit=` + `CLIP_PAGE_SIZE`, and the options `{ headers: { Accept: "application/json" } }`.
- If `response.ok` is false, throws `await errorFrom(response)`. Otherwise returns the parsed JSON body as a `ClipPage`.
- It does not catch what `fetchFn` throws.

`createClip`:

```ts
export async function createClip(clip: NewClip, fetchFn: typeof fetch = fetch): Promise<Clip>
```

- Calls `fetchFn("/api/clips", ...)` with the method `POST`, the headers `Content-Type: application/json` and `Accept: application/json`, and the body `JSON.stringify(clip)`.
- If `response.ok` is false, throws `await errorFrom(response)`. Otherwise returns the parsed JSON body as a `Clip`.
- It does not catch what `fetchFn` throws.

`clipDownloadUrl`:

```ts
export function clipDownloadUrl(clip: Clip): string | null
```

Returns `null` when `clip.file_url` is null. Otherwise returns `clip.file_url` followed by `?download=true`. That address makes a browser save the file instead of playing it.

`formatPosition`:

```ts
export function formatPosition(seconds: number): string
```

Formats a position in a video, rounded to a tenth of a second. A negative number counts as 0. Do the arithmetic in whole tenths of a second, so that 59.96 becomes `1:00.0` and not `0:60.0`:

1. `tenths = Math.max(0, Math.round(seconds * 10))`
2. `hours = Math.floor(tenths / 36000)`, `minutes = Math.floor((tenths % 36000) / 600)`
3. the seconds part is `((tenths % 600) / 10).toFixed(1)`, padded on the left with zeros to four characters, for example `05.3`
4. below one hour the result is minutes, a colon and the seconds part: `1:15.0`. From one hour on it is hours, minutes with two digits, and the seconds part: `1:02:05.4`.

| Input | Result |
|---|---|
| `0` | `0:00.0` |
| `5.25` | `0:05.3` |
| `59.96` | `1:00.0` |
| `75` | `1:15.0` |
| `3725.4` | `1:02:05.4` |
| `-3` | `0:00.0` |

### Create `frontend/src/clips.test.ts`
Exactly this content:

```ts
import { clipDownloadUrl, createClip, formatPosition, listClips } from "./clips";
import type { Clip } from "./clips";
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

/** A clip as the API would return it, with the given fields changed. */
function clip(changes: Partial<Clip> = {}): Clip {
  return {
    id: "c1",
    video_id: "v1",
    name: "First steps",
    start_seconds: 10,
    end_seconds: 20,
    status: "processing",
    duration_seconds: null,
    width: null,
    height: null,
    size_bytes: null,
    error: null,
    created_at: "2026-11-28T10:00:00Z",
    file_url: null,
    ...changes,
  };
}

describe("listClips", () => {
  it("asks for the clips of one video and returns the page", async () => {
    const page = { items: [clip()], total: 1 };
    const { fetchFn, calls } = fakeFetch(() => json(page));
    expect(await listClips("v1", fetchFn)).toEqual(page);
    expect(calls).toEqual([{ method: "GET", url: "/api/clips?video_id=v1&limit=200", text: null }]);
  });

  it("encodes the video id", async () => {
    const { fetchFn, calls } = fakeFetch(() => json({ items: [], total: 0 }));
    await listClips("a b&c", fetchFn);
    expect(calls[0].url).toBe("/api/clips?video_id=a%20b%26c&limit=200");
  });

  it("fails with the API's message", async () => {
    const { fetchFn } = fakeFetch(() => json({ detail: "database is down" }, 500));
    const error = await listClips("v1", fetchFn).catch((caught: unknown) => caught);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 500, message: "database is down" });
  });
});

describe("createClip", () => {
  it("sends what the person decided and returns the new clip", async () => {
    const { fetchFn, calls } = fakeFetch(() => json(clip(), 201));
    const asked = { video_id: "v1", name: "First steps", start_seconds: 10, end_seconds: 20 };
    expect(await createClip(asked, fetchFn)).toEqual(clip());
    expect(calls).toHaveLength(1);
    expect(calls[0].method).toBe("POST");
    expect(calls[0].url).toBe("/api/clips");
    expect(JSON.parse(calls[0].text ?? "")).toEqual(asked);
  });

  it("fails with the reason the API gives", async () => {
    const { fetchFn } = fakeFetch(() => json({ detail: "a clip must be at least 0.5 seconds long" }, 422));
    const asked = { video_id: "v1", name: "Blink", start_seconds: 10, end_seconds: 10.1 };
    await expect(createClip(asked, fetchFn)).rejects.toMatchObject({
      name: "ApiError",
      status: 422,
      message: "a clip must be at least 0.5 seconds long",
    });
  });

  it("fails with a general message when the API lists several problems", async () => {
    const { fetchFn } = fakeFetch(() => json({ detail: [{ msg: "Field required" }] }, 422));
    const asked = { video_id: "v1", name: "", start_seconds: 10, end_seconds: 20 };
    await expect(createClip(asked, fetchFn)).rejects.toMatchObject({ message: "request failed with status 422" });
  });
});

describe("clipDownloadUrl", () => {
  it("is the file's address with the download flag for a ready clip", () => {
    const ready = clip({ status: "ready", file_url: "/api/clips/c1/file" });
    expect(clipDownloadUrl(ready)).toBe("/api/clips/c1/file?download=true");
  });

  it("is null while the clip has no file", () => {
    expect(clipDownloadUrl(clip())).toBeNull();
  });
});

describe("formatPosition", () => {
  it.each([
    [0, "0:00.0"],
    [5.25, "0:05.3"],
    [9.94, "0:09.9"],
    [59.96, "1:00.0"],
    [75, "1:15.0"],
    [3600, "1:00:00.0"],
    [3725.4, "1:02:05.4"],
    [-3, "0:00.0"],
  ])("formats %d seconds as %s", (seconds, text) => {
    expect(formatPosition(seconds)).toBe(text);
  });
});
```

## Constraints
- TypeScript 7 in strict mode, Vitest 5. `describe`, `it` and `expect` are globals; do not import them.
- No new dependencies. Do not change `frontend/package.json` or `frontend/package-lock.json`.
- Do not create or change any file other than the three named above and your report.
- When you finish there must be no `frontend/node_modules` and no `frontend/dist` folder on the host.

## Settings
- runMinutes: 9
- reason: this machine has no dispatcher, so the supervisor starts the coder in the foreground, and its tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order.

- `docker compose build frontend-test`: exit code 0.
- `docker compose run --rm frontend-test`: exit code 0, and the output contains `69 passed`. (Before this task it reports `53 passed`.)
- `docker compose run --rm frontend-test npm run typecheck`: exit code 0.
