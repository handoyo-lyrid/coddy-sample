import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";

import ClipEditor from "./ClipEditor";
import type { Clip, NewClip } from "./clips";
import type { Video } from "./videos";

/** A ready video of 30 seconds. */
const VIDEO: Video = {
  id: "v1",
  filename: "beach.mp4",
  status: "ready",
  size_bytes: 329370,
  duration_seconds: 30,
  width: 640,
  height: 360,
  recorded_at: null,
  created_at: "2026-11-28T10:00:00Z",
  error: null,
  thumbnail_url: "/api/videos/v1/thumbnail",
  preview_url: "/api/videos/v1/preview",
};

/** The clip the API would answer with for what was asked. */
function made(asked: NewClip): Clip {
  return {
    id: "c1",
    ...asked,
    status: "processing",
    duration_seconds: null,
    width: null,
    height: null,
    size_bytes: null,
    error: null,
    created_at: "2026-11-28T10:05:00Z",
    file_url: null,
  };
}

/** A promise that the test settles by hand, to stand in for a slow request. */
function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

/** Render the editor with a player that stands at the given positions, one per press of a "Set" button. */
function renderEditor(positions: number[] = [], create: (clip: NewClip) => Promise<Clip> = async (asked) => made(asked)) {
  const onCreated = vi.fn();
  const getPosition = () => positions.shift() ?? 0;
  const view = render(<ClipEditor video={VIDEO} getPosition={getPosition} onCreated={onCreated} create={create} />);
  return { ...view, onCreated };
}

function typeName(name: string) {
  fireEvent.change(screen.getByLabelText("Name"), { target: { value: name } });
}

const exportButton = () => screen.getByRole("button", { name: "Export clip" }) as HTMLButtonElement;

describe("ClipEditor", () => {
  it("marks the whole video at first", () => {
    renderEditor();
    expect(screen.getByRole("heading", { name: "New clip" })).toBeTruthy();
    expect(screen.getByText("0:00.0 to 0:30.0 (30.0 seconds)")).toBeTruthy();
    expect((screen.getByLabelText("Start (seconds)") as HTMLInputElement).value).toBe("0");
    expect((screen.getByLabelText("End (seconds)") as HTMLInputElement).value).toBe("30");
  });

  it("takes the start and the end from the player, rounded to a tenth of a second", () => {
    renderEditor([10.04, 20.26]);
    fireEvent.click(screen.getByRole("button", { name: "Set start" }));
    fireEvent.click(screen.getByRole("button", { name: "Set end" }));
    expect(screen.getByText("0:10.0 to 0:20.3 (10.3 seconds)")).toBeTruthy();
    expect((screen.getByLabelText("Start (seconds)") as HTMLInputElement).value).toBe("10");
    expect((screen.getByLabelText("End (seconds)") as HTMLInputElement).value).toBe("20.3");
  });

  it("keeps the marks inside the video", () => {
    renderEditor([-2, 31.5]);
    fireEvent.click(screen.getByRole("button", { name: "Set start" }));
    fireEvent.click(screen.getByRole("button", { name: "Set end" }));
    expect(screen.getByText("0:00.0 to 0:30.0 (30.0 seconds)")).toBeTruthy();
  });

  it("lets a person correct the marks by typing", () => {
    renderEditor();
    fireEvent.change(screen.getByLabelText("Start (seconds)"), { target: { value: "12.5" } });
    fireEvent.change(screen.getByLabelText("End (seconds)"), { target: { value: "18" } });
    expect(screen.getByText("0:12.5 to 0:18.0 (5.5 seconds)")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("End (seconds)"), { target: { value: "" } });
    expect(screen.getByText("0:12.5 to 0:18.0 (5.5 seconds)")).toBeTruthy();
  });

  it("shows the marked part on the bar", () => {
    const { container } = renderEditor([7.5, 22.5]);
    fireEvent.click(screen.getByRole("button", { name: "Set start" }));
    fireEvent.click(screen.getByRole("button", { name: "Set end" }));
    const range = container.querySelector(".clip-bar .clip-bar-range") as HTMLElement;
    expect(range.style.left).toBe("25%");
    expect(range.style.width).toBe("50%");
  });

  it("asks for a name before a clip can be exported", () => {
    renderEditor();
    expect(exportButton().disabled).toBe(true);
    expect(screen.getByText("Give the clip a name.")).toBeTruthy();
    typeName("   ");
    expect(exportButton().disabled).toBe(true);
    typeName("First steps");
    expect(exportButton().disabled).toBe(false);
    expect(screen.queryByText("Give the clip a name.")).toBeNull();
  });

  it("does not export a clip that is shorter than half a second", () => {
    renderEditor([10, 10.4]);
    typeName("Blink");
    fireEvent.click(screen.getByRole("button", { name: "Set start" }));
    fireEvent.click(screen.getByRole("button", { name: "Set end" }));
    expect(exportButton().disabled).toBe(true);
    expect(screen.getByText("A clip must be at least half a second long.")).toBeTruthy();
  });

  it("sends the clip, hands the answer on, and empties the name for the next one", async () => {
    const create = vi.fn(async (asked: NewClip) => made(asked));
    const { onCreated } = renderEditor([10, 20], create);
    fireEvent.click(screen.getByRole("button", { name: "Set start" }));
    fireEvent.click(screen.getByRole("button", { name: "Set end" }));
    typeName("  First steps ");
    fireEvent.click(exportButton());
    const asked = { video_id: "v1", name: "First steps", start_seconds: 10, end_seconds: 20 };
    await waitFor(() => expect(onCreated).toHaveBeenCalledWith(made(asked)));
    expect(create).toHaveBeenCalledTimes(1);
    expect(create).toHaveBeenCalledWith(asked);
    expect((screen.getByLabelText("Name") as HTMLInputElement).value).toBe("");
    expect(screen.getByText("0:10.0 to 0:20.0 (10.0 seconds)")).toBeTruthy();
  });

  it("cannot be sent twice while the request is on its way", async () => {
    const pending = deferred<Clip>();
    const create = vi.fn(() => pending.promise);
    renderEditor([], create);
    typeName("First steps");
    fireEvent.click(exportButton());
    expect(exportButton().disabled).toBe(true);
    fireEvent.click(exportButton());
    expect(create).toHaveBeenCalledTimes(1);
    await act(async () => {
      pending.resolve(made({ video_id: "v1", name: "First steps", start_seconds: 0, end_seconds: 30 }));
    });
  });

  it("says why an export was refused and keeps what was typed", async () => {
    const create = vi.fn(async () => {
      throw new Error("video is not ready");
    });
    const { onCreated } = renderEditor([], create);
    typeName("First steps");
    fireEvent.click(exportButton());
    expect(await screen.findByText("Export failed: video is not ready")).toBeTruthy();
    expect(onCreated).not.toHaveBeenCalled();
    expect((screen.getByLabelText("Name") as HTMLInputElement).value).toBe("First steps");
    expect(exportButton().disabled).toBe(false);
  });
});
