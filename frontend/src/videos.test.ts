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
