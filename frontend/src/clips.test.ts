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
