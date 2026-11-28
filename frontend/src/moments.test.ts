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
