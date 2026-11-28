import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";

import MomentList from "./MomentList";
import type { AcceptedMoment, Moment, MomentChange, VideoMoments } from "./moments";
import { ApiError } from "./videos";

/** A suggested moment with the given fields changed. */
function moment(changes: Partial<Moment> = {}): Moment {
  return {
    id: "m1",
    video_id: "v1",
    rank: 1,
    score: 0.9,
    reason: "Loud: 30 dB louder than the rest of the video.",
    signals: [],
    suggested_start_seconds: 12,
    suggested_end_seconds: 18,
    start_seconds: 12,
    end_seconds: 18,
    status: "suggested",
    clip_id: null,
    updated_at: "2026-11-28T10:00:00Z",
    ...changes,
  };
}

/** An answer of the moments API with this analysis status and these moments. */
function answer(status: VideoMoments["analysis_status"], items: Moment[] = [], error: string | null = null): VideoMoments {
  return { analysis_status: status, analysis_error: error, items };
}

const TWO = [
  moment(),
  moment({ id: "m2", rank: 2, score: 0.4, reason: "A new scene starts.", start_seconds: 3, end_seconds: 6 }),
];

/** Render the list for a video of 60 seconds with the given fakes; returns the callbacks. */
function renderList(list: (videoId: string) => Promise<VideoMoments>, start = vi.fn(async () => {})) {
  const onPlay = vi.fn();
  const onAccepted = vi.fn();
  const update = vi.fn(async (id: string, change: MomentChange) => ({ ...TWO.find((m) => m.id === id)!, ...change }) as Moment);
  const accept = vi.fn(async (id: string, name: string): Promise<AcceptedMoment> => ({
    moment: { ...TWO.find((m) => m.id === id)!, status: "accepted", clip_id: "c1" },
    clip: {
      id: "c1",
      video_id: "v1",
      name,
      start_seconds: 12,
      end_seconds: 18,
      status: "processing",
      duration_seconds: null,
      width: null,
      height: null,
      size_bytes: null,
      error: null,
      created_at: "2026-11-28T10:05:00Z",
      file_url: null,
    },
  }));
  const view = render(
    <MomentList
      videoId="v1"
      durationSeconds={60}
      onPlay={onPlay}
      onAccepted={onAccepted}
      list={list}
      start={start}
      update={update}
      accept={accept}
    />,
  );
  return { ...view, onPlay, onAccepted, start };
}

describe("MomentList", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it("shows the moments best first and places them on the bar", async () => {
    const { container } = renderList(async () => answer("done", TWO));
    expect(await screen.findByText("#1 0:12.0 to 0:18.0")).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Suggested moments" })).toBeTruthy();
    const titles = [...container.querySelectorAll(".moment-title")].map((title) => title.textContent);
    expect(titles).toEqual(["#1 0:12.0 to 0:18.0", "#2 0:03.0 to 0:06.0"]);
    const mark = screen.getByRole("button", { name: "Play moment 1" }) as HTMLButtonElement;
    expect(mark.style.left).toBe("20%");
    expect(mark.style.width).toBe("10%");
  });

  it("plays a moment from the bar", async () => {
    const { onPlay } = renderList(async () => answer("done", TWO));
    fireEvent.click(await screen.findByRole("button", { name: "Play moment 2" }));
    expect(onPlay).toHaveBeenCalledWith(3);
  });

  it("keeps a dismissed moment in the list but takes it off the bar", async () => {
    renderList(async () => answer("done", [moment(), moment({ id: "m2", rank: 2, status: "dismissed" })]));
    expect(await screen.findByText("Dismissed.")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Play moment 1" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Play moment 2" })).toBeNull();
  });

  it("takes a moment off the bar as soon as it is dismissed", async () => {
    renderList(async () => answer("done", TWO));
    await screen.findByRole("button", { name: "Play moment 1" });
    fireEvent.click(screen.getAllByRole("button", { name: "Dismiss" })[0]);
    await waitFor(() => expect(screen.queryByRole("button", { name: "Play moment 1" })).toBeNull());
    expect(screen.getByText("Dismissed.")).toBeTruthy();
  });

  it("tells the page when a moment was accepted", async () => {
    const { onAccepted } = renderList(async () => answer("done", TWO));
    await screen.findByText("#1 0:12.0 to 0:18.0");
    fireEvent.change(screen.getAllByLabelText("Clip name")[0], { target: { value: "Cheering" } });
    fireEvent.click(screen.getAllByRole("button", { name: "Accept and export" })[0]);
    await waitFor(() => expect(onAccepted).toHaveBeenCalledTimes(1));
    expect(onAccepted.mock.calls[0][0].clip.name).toBe("Cheering");
    expect(await screen.findByText("Accepted: its clip is in the list below.")).toBeTruthy();
  });

  it("offers to find moments in a video that was never analysed", async () => {
    const answers = [answer(null), answer("queued")];
    const list = vi.fn(async () => answers.shift() ?? answer("queued"));
    const { start } = renderList(list);
    expect(await screen.findByText(/This video has not been searched for moments yet\./)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Find moments" }));
    expect(await screen.findByText("Finding moments... This takes about a quarter of the video's length.")).toBeTruthy();
    expect(start).toHaveBeenCalledWith("v1");
    expect(list).toHaveBeenCalledTimes(2);
  });

  it("shows why the analysis failed and offers to try again", async () => {
    const { start } = renderList(async () => answer("failed", [], "ffmpeg failed: broken file"));
    expect(await screen.findByText(/Finding moments failed: ffmpeg failed: broken file/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    await waitFor(() => expect(start).toHaveBeenCalledWith("v1"));
  });

  it("shows why the analysis could not be started", async () => {
    const start = vi.fn(async () => {
      throw new ApiError(409, "analysis is already queued");
    });
    renderList(async () => answer(null), start);
    fireEvent.click(await screen.findByRole("button", { name: "Find moments" }));
    expect(await screen.findByText("Could not start: analysis is already queued")).toBeTruthy();
  });

  it("says so when the analysis found nothing", async () => {
    renderList(async () => answer("done"));
    expect(await screen.findByText("No moments found in this video.")).toBeTruthy();
  });

  it("shows why the moments could not be loaded", async () => {
    renderList(async () => {
      throw new ApiError(404, "video not found");
    });
    expect(await screen.findByText("The moments could not be loaded: video not found")).toBeTruthy();
  });

  it("asks again every three seconds while the analysis is queued, and stops when it is done", async () => {
    vi.useFakeTimers();
    const answers = [answer("queued"), answer("queued"), answer("done", TWO)];
    const list = vi.fn(async () => answers.shift() ?? answer("done", TWO));
    renderList(list);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(0);
    });
    expect(list).toHaveBeenCalledTimes(1);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(3000);
    });
    expect(list).toHaveBeenCalledTimes(2);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(3000);
    });
    expect(list).toHaveBeenCalledTimes(3);
    expect(screen.getByText("#1 0:12.0 to 0:18.0")).toBeTruthy();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(9000);
    });
    expect(list).toHaveBeenCalledTimes(3);
  });
});
