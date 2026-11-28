# 021: Frontend client for the videos API

## Goal
A TypeScript module, `frontend/src/videos.ts`, that the library page (a later task) will use to talk to the backend: the shape of a video, a function that lists the library, a function that uploads a file in parts, and two small formatting helpers. This task adds the module and its tests. It changes nothing a person can see yet.

## Context
- The backend API already exists. What this module needs from it:

  | Request | Success answer |
  |---|---|
  | `GET /api/videos?limit=200` | 200, `{"items": [video, ...], "total": 3}` (newest first; 200 is the largest `limit` allowed) |
  | `POST /api/videos` with JSON `{"filename": "beach.mp4", "size_bytes": 10, "content_type": "video/mp4"}` (`content_type` may be `null`) | 201, `{"video": video, "part_size": 16777216, "part_count": 1}` |
  | `PUT /api/videos/{id}/parts/{n}` with the bytes of part `n` as the body (parts are numbered from 1) | 204, no body |
  | `POST /api/videos/{id}/complete`, no body | 200, the video, now with status `processing` |
  | `DELETE /api/videos/{id}` (cancels an unfinished upload) | 204, no body |

- A video in these answers is a JSON object with exactly the fields of the `Video` interface below.
- An error answer has a JSON body `{"detail": ...}`. `detail` is usually a string, for example `{"detail": "file is too large"}`. For one error it is an object with a `message`: `{"detail": {"message": "upload is incomplete", "missing_parts": [2]}}`. For validation errors it is a list. An error that comes from the proxy in front of the backend may have a body that is not JSON at all.
- Every part except the last is exactly `part_size` bytes long. The last part is whatever is left.
- A file must never be read into memory whole. `file.slice(begin, end)` returns a piece of the file without reading it, and `fetch` sends that piece as the request body.
- Imitate `frontend/src/health.ts` for the way the fetch function is passed in as a parameter, and `frontend/src/health.test.ts` for the way tests fake it.

## Files

### Create `frontend/src/videos.ts`
The module exports exactly these names: `VideoStatus`, `Video`, `VideoPage`, `LIBRARY_PAGE_SIZE`, `MAX_PART_TRIES`, `ApiError`, `listVideos`, `uploadVideo`, `formatDuration`, `formatSize`. Helper functions that are not in this list are allowed, but must not be exported. Document the file and everything in it the way the coder guide's "Documentation style" says for TypeScript.

Types and constants, exactly:

```ts
export type VideoStatus = "uploading" | "processing" | "ready" | "failed";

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

export interface VideoPage {
  items: Video[];
  total: number;
}

export const LIBRARY_PAGE_SIZE = 200;

export const MAX_PART_TRIES = 3;
```

In the comments say: `recorded_at` and `created_at` are ISO 8601 strings; `error` is only set when the status is `failed`; `thumbnail_url` and `preview_url` are paths such as `/api/videos/{id}/thumbnail` and are only set when the status is `ready`.

`ApiError`:

```ts
export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string)
}
```

The constructor passes `message` to `Error`, sets `this.name` to `"ApiError"` and stores `status` (the HTTP status code).

**Turning an error answer into an `ApiError`** (write this once, as a helper that is not exported, and use it everywhere below). Given a `Response` whose `ok` is false:

1. Start with the message `request failed with status N`, where N is `response.status`.
2. Try to read the body as JSON. If that throws, keep the message from step 1.
3. If the body is an object and its `detail` is a string, the message is that string.
4. Otherwise, if `detail` is an object and its `message` is a string, the message is that string.
5. In every other case keep the message from step 1.
6. The result is `new ApiError(response.status, message)`.

`listVideos`:

```ts
export async function listVideos(fetchFn: typeof fetch = fetch): Promise<VideoPage>
```

- Calls `fetchFn("/api/videos?limit=200", { headers: { Accept: "application/json" } })`. Build the URL from `LIBRARY_PAGE_SIZE`.
- If `response.ok` is false, throws the `ApiError` for that response.
- Otherwise returns the parsed JSON body as a `VideoPage`.
- It does not catch what `fetchFn` throws.

`uploadVideo`:

```ts
export async function uploadVideo(
  file: File,
  onProgress: (fraction: number) => void = () => {},
  fetchFn: typeof fetch = fetch,
): Promise<Video>
```

Steps, in this order:

1. If `file.size` is 0, throw `new Error("the file is empty")`. No request is made.
2. `POST /api/videos` with the headers `Content-Type: application/json` and `Accept: application/json` and the body `JSON.stringify({ filename: file.name, size_bytes: file.size, content_type: file.type || null })`. If the answer is not ok, throw its `ApiError`. Nothing is cancelled in this case, because no upload exists yet.
3. From the answer take `video.id`, `part_size` and `part_count`. Call `onProgress(0)`.
4. For each part number `n` from 1 to `part_count`, one after the other (never two at the same time): send the piece `file.slice((n - 1) * part_size, n * part_size)` as described under "Sending one part" below, then call `onProgress(n / part_count)`.
5. `POST /api/videos/{id}/complete` with the header `Accept: application/json` and no body. If the answer is not ok, throw its `ApiError`. Otherwise return the parsed JSON body as a `Video`.
6. If step 4 or step 5 throws: send `DELETE /api/videos/{id}` to cancel the unfinished upload, ignore whatever that request answers or throws, and then throw the error from step 4 or 5 again, unchanged.

**Sending one part** (a helper that is not exported): `PUT /api/videos/{id}/parts/{n}` with the header `Content-Type: application/octet-stream` and the piece as the body. Try up to `MAX_PART_TRIES` times:

| What happens on a try | What to do |
|---|---|
| The answer is ok | Done. Stop trying. |
| The answer has a status of 500 or higher | Remember its `ApiError` and try again. |
| The answer has any other status that is not ok (400 to 499) | Throw its `ApiError` at once. Do not try again: the request itself is wrong. |
| `fetchFn` throws (the server cannot be reached) | Remember what it threw and try again. |

When all tries are used up, throw the last remembered error. Do not wait between tries.

`formatDuration`:

```ts
export function formatDuration(seconds: number): string
```

Drops the fraction of a second (rounds down; a negative number counts as 0). Below one hour the result is minutes, a colon, and seconds with two digits: `75` gives `"1:15"`, `5.9` gives `"0:05"`, `0` gives `"0:00"`. From one hour on it is hours, minutes with two digits, seconds with two digits: `3600` gives `"1:00:00"`, `3725` gives `"1:02:05"`.

`formatSize`:

```ts
export function formatSize(bytes: number): string
```

Below 1024 the result is the number and ` B`: `1023` gives `"1023 B"`. From 1024 on, divide by 1024 until the value is below 1024 or the unit is GB, and write the value with exactly one decimal and the unit `KB`, `MB` or `GB`: `1024` gives `"1.0 KB"`, `1536` gives `"1.5 KB"`, `5242880` gives `"5.0 MB"`. There is no unit above GB: 2048 GB of bytes gives `"2048.0 GB"`.

### Create `frontend/src/videos.test.ts`
Exactly this content:

```ts
import { ApiError, formatDuration, formatSize, listVideos, uploadVideo } from "./videos";
import type { Video } from "./videos";

/** What the fake fetch remembers about one call. */
interface Call {
  method: string;
  url: string;
  /** The body when it was text, for example JSON. */
  text: string | null;
  /** The size of the body when it was a piece of a file. */
  size: number | null;
}

/** What the fake fetch does for one call: answer with a response, or fail like an unreachable server. */
type Answer = Response | Error;

/** A stand-in for fetch that records every call and asks `answer` what to do. */
function fakeFetch(answer: (call: Call) => Answer): { fetchFn: typeof fetch; calls: Call[] } {
  const calls: Call[] = [];
  const fetchFn = (async (input: RequestInfo | URL, init?: RequestInit) => {
    const body = init?.body;
    const call: Call = {
      method: init?.method ?? "GET",
      url: String(input),
      text: typeof body === "string" ? body : null,
      size: body instanceof Blob ? body.size : null,
    };
    calls.push(call);
    const result = answer(call);
    if (result instanceof Error) {
      throw result;
    }
    return result;
  }) as typeof fetch;
  return { fetchFn, calls };
}

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status });
}

function video(status: Video["status"]): Video {
  return {
    id: "v1",
    filename: "beach.mp4",
    status,
    size_bytes: 10,
    duration_seconds: null,
    width: null,
    height: null,
    recorded_at: null,
    created_at: "2026-11-28T10:00:00Z",
    error: null,
    thumbnail_url: null,
    preview_url: null,
  };
}

/** A file of `size` bytes. */
function fileOf(size: number, type = "video/mp4"): File {
  return new File([new Uint8Array(size)], "beach.mp4", { type });
}

/**
 * Answers like the API does for an upload with parts of 4 bytes, so a file of 10 bytes has 3 parts.
 * `part` decides the answer to each request that sends a part; everything else succeeds.
 */
function uploadApi(part: (call: Call) => Answer = () => new Response(null, { status: 204 })) {
  return fakeFetch((call) => {
    if (call.method === "POST" && call.url === "/api/videos") {
      return json({ video: video("uploading"), part_size: 4, part_count: 3 }, 201);
    }
    if (call.method === "PUT") {
      return part(call);
    }
    if (call.method === "POST" && call.url === "/api/videos/v1/complete") {
      return json(video("processing"));
    }
    if (call.method === "DELETE" && call.url === "/api/videos/v1") {
      return new Response(null, { status: 204 });
    }
    return json({ detail: "unexpected request" }, 500);
  });
}

function summary(calls: Call[]): string[] {
  return calls.map((call) => `${call.method} ${call.url}`);
}

describe("listVideos", () => {
  it("asks for the newest 200 videos and returns the page", async () => {
    const page = { items: [video("ready")], total: 1 };
    const { fetchFn, calls } = fakeFetch(() => json(page));
    expect(await listVideos(fetchFn)).toEqual(page);
    expect(summary(calls)).toEqual(["GET /api/videos?limit=200"]);
  });

  it("fails with the API's message", async () => {
    const { fetchFn } = fakeFetch(() => json({ detail: "database is down" }, 500));
    const error = await listVideos(fetchFn).catch((caught: unknown) => caught);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ name: "ApiError", status: 500, message: "database is down" });
  });

  it("fails with a general message when the answer is not JSON", async () => {
    const { fetchFn } = fakeFetch(() => new Response("<html>Bad Gateway</html>", { status: 502 }));
    await expect(listVideos(fetchFn)).rejects.toMatchObject({ status: 502, message: "request failed with status 502" });
  });
});

describe("uploadVideo", () => {
  it("creates the video, sends the parts in order and completes the upload", async () => {
    const { fetchFn, calls } = uploadApi();
    const result = await uploadVideo(fileOf(10), undefined, fetchFn);
    expect(result).toEqual(video("processing"));
    expect(summary(calls)).toEqual([
      "POST /api/videos",
      "PUT /api/videos/v1/parts/1",
      "PUT /api/videos/v1/parts/2",
      "PUT /api/videos/v1/parts/3",
      "POST /api/videos/v1/complete",
    ]);
    expect(JSON.parse(calls[0].text ?? "")).toEqual({ filename: "beach.mp4", size_bytes: 10, content_type: "video/mp4" });
    expect(calls.slice(1, 4).map((call) => call.size)).toEqual([4, 4, 2]);
  });

  it("sends no content type when the browser does not know one", async () => {
    const { fetchFn, calls } = uploadApi();
    await uploadVideo(fileOf(10, ""), undefined, fetchFn);
    expect(JSON.parse(calls[0].text ?? "")).toEqual({ filename: "beach.mp4", size_bytes: 10, content_type: null });
  });

  it("reports progress after the start and after every part", async () => {
    const { fetchFn } = uploadApi();
    const progress: number[] = [];
    await uploadVideo(fileOf(10), (fraction) => progress.push(fraction), fetchFn);
    expect(progress).toEqual([0, 1 / 3, 2 / 3, 1]);
  });

  it("tries a part again after a server error and after a network failure", async () => {
    const answers: Answer[] = [json({ detail: "storage is down" }, 503), new TypeError("Failed to fetch")];
    const { fetchFn, calls } = uploadApi((call) => {
      if (call.url.endsWith("/parts/2") && answers.length > 0) {
        return answers.shift() as Answer;
      }
      return new Response(null, { status: 204 });
    });
    expect(await uploadVideo(fileOf(10), undefined, fetchFn)).toEqual(video("processing"));
    expect(summary(calls)).toEqual([
      "POST /api/videos",
      "PUT /api/videos/v1/parts/1",
      "PUT /api/videos/v1/parts/2",
      "PUT /api/videos/v1/parts/2",
      "PUT /api/videos/v1/parts/2",
      "PUT /api/videos/v1/parts/3",
      "POST /api/videos/v1/complete",
    ]);
  });

  it("gives up after three tries, cancels the upload and fails with the last error", async () => {
    const { fetchFn, calls } = uploadApi(() => json({ detail: "storage is down" }, 503));
    await expect(uploadVideo(fileOf(10), undefined, fetchFn)).rejects.toMatchObject({ status: 503, message: "storage is down" });
    expect(summary(calls)).toEqual([
      "POST /api/videos",
      "PUT /api/videos/v1/parts/1",
      "PUT /api/videos/v1/parts/1",
      "PUT /api/videos/v1/parts/1",
      "DELETE /api/videos/v1",
    ]);
  });

  it("does not try again when the API says the request is wrong", async () => {
    const { fetchFn, calls } = uploadApi(() => json({ detail: "part 1 must be exactly 4 bytes" }, 400));
    await expect(uploadVideo(fileOf(10), undefined, fetchFn)).rejects.toMatchObject({ status: 400, message: "part 1 must be exactly 4 bytes" });
    expect(summary(calls)).toEqual(["POST /api/videos", "PUT /api/videos/v1/parts/1", "DELETE /api/videos/v1"]);
  });

  it("cancels the upload when completing fails", async () => {
    const { fetchFn, calls } = fakeFetch((call) => {
      if (call.method === "POST" && call.url === "/api/videos") {
        return json({ video: video("uploading"), part_size: 16, part_count: 1 }, 201);
      }
      if (call.url === "/api/videos/v1/complete") {
        return json({ detail: { message: "upload is incomplete", missing_parts: [1] } }, 409);
      }
      return new Response(null, { status: 204 });
    });
    await expect(uploadVideo(fileOf(10), undefined, fetchFn)).rejects.toMatchObject({ status: 409, message: "upload is incomplete" });
    expect(summary(calls)).toEqual([
      "POST /api/videos",
      "PUT /api/videos/v1/parts/1",
      "POST /api/videos/v1/complete",
      "DELETE /api/videos/v1",
    ]);
  });

  it("fails with the original error when the server cannot be reached at all", async () => {
    const { fetchFn, calls } = fakeFetch((call) => {
      if (call.method === "POST") {
        return json({ video: video("uploading"), part_size: 4, part_count: 3 }, 201);
      }
      return new TypeError("Failed to fetch");
    });
    const error = await uploadVideo(fileOf(10), undefined, fetchFn).catch((caught: unknown) => caught);
    expect(error).toBeInstanceOf(TypeError);
    expect((error as Error).message).toBe("Failed to fetch");
    expect(summary(calls)).toEqual([
      "POST /api/videos",
      "PUT /api/videos/v1/parts/1",
      "PUT /api/videos/v1/parts/1",
      "PUT /api/videos/v1/parts/1",
      "DELETE /api/videos/v1",
    ]);
  });

  it("fails without cancelling when the video cannot be created", async () => {
    const { fetchFn, calls } = fakeFetch(() => json({ detail: "file is too large" }, 413));
    await expect(uploadVideo(fileOf(10), undefined, fetchFn)).rejects.toMatchObject({ status: 413, message: "file is too large" });
    expect(summary(calls)).toEqual(["POST /api/videos"]);
  });

  it("refuses an empty file without calling the API", async () => {
    const { fetchFn, calls } = uploadApi();
    await expect(uploadVideo(fileOf(0), undefined, fetchFn)).rejects.toThrow("the file is empty");
    expect(calls).toEqual([]);
  });
});

describe("formatDuration", () => {
  it.each([
    [0, "0:00"],
    [5.9, "0:05"],
    [75, "1:15"],
    [3600, "1:00:00"],
    [3725, "1:02:05"],
  ])("formats %d seconds as %s", (seconds, text) => {
    expect(formatDuration(seconds)).toBe(text);
  });
});

describe("formatSize", () => {
  it.each([
    [0, "0 B"],
    [1023, "1023 B"],
    [1024, "1.0 KB"],
    [1536, "1.5 KB"],
    [5 * 1024 ** 2, "5.0 MB"],
    [3.5 * 1024 ** 3, "3.5 GB"],
    [2048 * 1024 ** 3, "2048.0 GB"],
  ])("formats %d bytes as %s", (bytes, text) => {
    expect(formatSize(bytes)).toBe(text);
  });
});
```

## Constraints
- TypeScript 7 in strict mode, React 19, Vitest 5. `describe`, `it` and `expect` are globals; do not import them.
- No new dependencies. Do not change `frontend/package.json` or `frontend/package-lock.json`.
- Do not use `XMLHttpRequest`, `FileReader`, `file.arrayBuffer()`, `file.text()` or `file.stream()`: the only thing done with the file is `file.slice`, `file.name`, `file.size` and `file.type`.
- Do not create or change any file other than the two named above and your report. In particular do not change `frontend/src/App.tsx`, `frontend/src/health.ts` or anything under `backend/`.
- When you finish there must be no `frontend/node_modules` and no `frontend/dist` folder on the host.

## Settings
- runMinutes: 9
- reason: this machine has no dispatcher, so the supervisor starts the coder in the foreground, and its tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order.

- `docker compose build frontend-test`: exit code 0.
- `docker compose run --rm frontend-test`: exit code 0, and the output contains `37 passed`. (Before this task it reports `12 passed`.)
- `docker compose run --rm frontend-test npm run typecheck`: exit code 0.
- `git grep --no-index -c "XMLHttpRequest" -- frontend/src/videos.ts`: prints nothing, exit code 1.
