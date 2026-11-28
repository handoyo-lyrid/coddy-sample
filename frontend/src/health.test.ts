import { loadStatus } from "./health";

function fakeFetch(body: unknown, status = 200): typeof fetch {
  return (async () => new Response(JSON.stringify(body), { status })) as typeof fetch;
}

const UNREACHABLE = [
  { key: "backend", label: "Backend", state: "error", detail: "unreachable" },
  { key: "database", label: "Database", state: "unknown", detail: null },
  { key: "storage", label: "Object storage", state: "unknown", detail: null },
];

describe("loadStatus", () => {
  it("reports everything ok", async () => {
    const rows = await loadStatus(fakeFetch({ status: "ok", checks: { database: { status: "ok" }, storage: { status: "ok" } } }));
    expect(rows).toEqual([
      { key: "backend", label: "Backend", state: "ok", detail: null },
      { key: "database", label: "Database", state: "ok", detail: null },
      { key: "storage", label: "Object storage", state: "ok", detail: null },
    ]);
  });

  it("reports a failing check from a 503 response", async () => {
    const rows = await loadStatus(fakeFetch({ status: "degraded", checks: { database: { status: "ok" }, storage: { status: "error", detail: "EndpointConnectionError" } } }, 503));
    expect(rows[0]).toEqual({ key: "backend", label: "Backend", state: "ok", detail: null });
    expect(rows[2]).toEqual({ key: "storage", label: "Object storage", state: "error", detail: "EndpointConnectionError" });
  });

  it("reports the backend unreachable when fetch fails", async () => {
    const failing = (async () => { throw new TypeError("Failed to fetch"); }) as typeof fetch;
    expect(await loadStatus(failing)).toEqual(UNREACHABLE);
  });

  it("reports the backend unreachable when the body is not JSON", async () => {
    const html = (async () => new Response("<html>Bad Gateway</html>", { status: 502 })) as typeof fetch;
    expect(await loadStatus(html)).toEqual(UNREACHABLE);
  });

  it("reports the backend unreachable when the body has no checks", async () => {
    expect(await loadStatus(fakeFetch({ detail: "Not Found" }, 404))).toEqual(UNREACHABLE);
  });

  it("reports a missing check as unknown", async () => {
    const rows = await loadStatus(fakeFetch({ status: "ok", checks: { database: { status: "ok" } } }));
    expect(rows[2]).toEqual({ key: "storage", label: "Object storage", state: "unknown", detail: null });
  });

  it("requests /api/health", async () => {
    const calls: unknown[] = [];
    const recording = (async (input: RequestInfo | URL) => { calls.push(input); return new Response("{}"); }) as typeof fetch;
    await loadStatus(recording);
    expect(calls).toEqual(["/api/health"]);
  });
});
