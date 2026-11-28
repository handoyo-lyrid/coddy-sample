import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";

import StatusPage from "./StatusPage";
import type { StatusRow } from "./health";

const MIXED: StatusRow[] = [
  { key: "backend", label: "Backend", state: "ok", detail: null },
  { key: "database", label: "Database", state: "ok", detail: null },
  { key: "storage", label: "Object storage", state: "error", detail: "EndpointConnectionError" },
];

const UNREACHABLE: StatusRow[] = [
  { key: "backend", label: "Backend", state: "error", detail: "unreachable" },
  { key: "database", label: "Database", state: "unknown", detail: null },
  { key: "storage", label: "Object storage", state: "unknown", detail: null },
];

describe("StatusPage", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it("shows its heading and a waiting message before the first result", () => {
    render(<StatusPage load={() => new Promise<StatusRow[]>(() => {})} />);
    expect(screen.getByRole("heading", { name: "System status" })).toBeTruthy();
    expect(screen.getByText("Checking...")).toBeTruthy();
  });

  it("shows one row per service with its state", async () => {
    render(<StatusPage load={async () => MIXED} />);
    expect(await screen.findByText("Object storage")).toBeTruthy();
    expect(screen.getByText("Backend")).toBeTruthy();
    expect(screen.getByText("Database")).toBeTruthy();
    expect(screen.getAllByText("OK")).toHaveLength(2);
    expect(screen.getByText("Error (EndpointConnectionError)")).toBeTruthy();
    expect(screen.queryByText("Checking...")).toBeNull();
  });

  it("shows unknown for services it cannot ask about", async () => {
    render(<StatusPage load={async () => UNREACHABLE} />);
    expect(await screen.findByText("Error (unreachable)")).toBeTruthy();
    expect(screen.getAllByText("Unknown")).toHaveLength(2);
  });

  it("loads again when the button is pressed", async () => {
    const load = vi.fn(async () => MIXED);
    render(<StatusPage load={load} />);
    await screen.findByText("Backend");
    expect(load).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: "Check again" }));
    await waitFor(() => expect(load).toHaveBeenCalledTimes(2));
  });

  it("loads again every 10 seconds", async () => {
    vi.useFakeTimers();
    const load = vi.fn(async () => MIXED);
    render(<StatusPage load={load} />);
    expect(load).toHaveBeenCalledTimes(1);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(10000);
    });
    expect(load).toHaveBeenCalledTimes(2);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(10000);
    });
    expect(load).toHaveBeenCalledTimes(3);
  });
});
