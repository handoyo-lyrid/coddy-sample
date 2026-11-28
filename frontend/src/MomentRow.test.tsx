import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import MomentRow from "./MomentRow";
import type { AcceptedMoment, Moment, MomentChange } from "./moments";
import { ApiError } from "./videos";

/** A suggested moment from 0:11 to 0:17, with the given fields changed. */
function moment(changes: Partial<Moment> = {}): Moment {
  return {
    id: "m1",
    video_id: "v1",
    rank: 2,
    score: 0.864,
    reason: "Loud: 30 dB louder than the rest of the video. A new scene starts.",
    signals: [],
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

/** What the fake accept returns for a moment accepted with this name and range. */
function acceptedAs(name: string, start: number, end: number): AcceptedMoment {
  return {
    moment: moment({ status: "accepted", clip_id: "c1", start_seconds: start, end_seconds: end }),
    clip: {
      id: "c1",
      video_id: "v1",
      name,
      start_seconds: start,
      end_seconds: end,
      status: "processing",
      duration_seconds: null,
      width: null,
      height: null,
      size_bytes: null,
      error: null,
      created_at: "2026-11-28T10:05:00Z",
      file_url: null,
    },
  };
}

/** Render the row with fakes that answer as the API would; returns the fakes and the callbacks. */
function renderRow(shown: Moment = moment()) {
  const onPlay = vi.fn();
  const onChanged = vi.fn();
  const onAccepted = vi.fn();
  const update = vi.fn(async (_id: string, change: MomentChange) => moment({ ...shown, ...change }));
  const accept = vi.fn(async (_id: string, name: string, start: number, end: number) => acceptedAs(name, start, end));
  const view = render(
    <ul>
      <MomentRow moment={shown} onPlay={onPlay} onChanged={onChanged} onAccepted={onAccepted} update={update} accept={accept} />
    </ul>,
  );
  return { ...view, onPlay, onChanged, onAccepted, update, accept };
}

const button = (name: string) => screen.getByRole("button", { name }) as HTMLButtonElement;

describe("MomentRow", () => {
  it("shows the rank, the range, the score out of 100 and the reason", () => {
    renderRow();
    expect(screen.getByText("#2 0:11.0 to 0:17.0")).toBeTruthy();
    expect(screen.getByText("Score 86")).toBeTruthy();
    expect(screen.getByText("Loud: 30 dB louder than the rest of the video. A new scene starts.")).toBeTruthy();
  });

  it("asks the player to play from the start of the moment", () => {
    const { onPlay } = renderRow();
    fireEvent.click(button("Play"));
    expect(onPlay).toHaveBeenCalledWith(11);
  });

  it("dismisses the moment and reports the saved moment", async () => {
    const { update, onChanged } = renderRow();
    fireEvent.click(button("Dismiss"));
    await waitFor(() => expect(onChanged).toHaveBeenCalledTimes(1));
    expect(update).toHaveBeenCalledWith("m1", { status: "dismissed" });
    expect(onChanged.mock.calls[0][0].status).toBe("dismissed");
  });

  it("offers only Restore for a dismissed moment", async () => {
    const { update, onChanged } = renderRow(moment({ status: "dismissed" }));
    expect(screen.getByText("Dismissed.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Play" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Accept and export" })).toBeNull();
    fireEvent.click(button("Restore"));
    await waitFor(() => expect(onChanged).toHaveBeenCalledTimes(1));
    expect(update).toHaveBeenCalledWith("m1", { status: "suggested" });
  });

  it("saves adjusted times, rounded to a tenth of a second", async () => {
    const { update, onChanged } = renderRow();
    expect(button("Save times").disabled).toBe(true);
    fireEvent.change(screen.getByLabelText("Moment start (seconds)"), { target: { value: "12.04" } });
    fireEvent.change(screen.getByLabelText("Moment end (seconds)"), { target: { value: "16.46" } });
    expect(button("Save times").disabled).toBe(false);
    fireEvent.click(button("Save times"));
    await waitFor(() => expect(onChanged).toHaveBeenCalledTimes(1));
    expect(update).toHaveBeenCalledWith("m1", { start_seconds: 12, end_seconds: 16.5 });
  });

  it("leaves a field alone when what is typed is not a number", () => {
    renderRow();
    fireEvent.change(screen.getByLabelText("Moment start (seconds)"), { target: { value: "" } });
    expect((screen.getByLabelText("Moment start (seconds)") as HTMLInputElement).value).toBe("11");
    expect(button("Save times").disabled).toBe(true);
  });

  it("shows why a change could not be saved", async () => {
    const { update } = renderRow();
    update.mockRejectedValueOnce(new ApiError(422, "a clip must be at least 0.5 seconds long"));
    fireEvent.change(screen.getByLabelText("Moment start (seconds)"), { target: { value: "16.8" } });
    fireEvent.click(button("Save times"));
    expect(await screen.findByText("Could not save: a clip must be at least 0.5 seconds long")).toBeTruthy();
    expect(button("Save times").disabled).toBe(false);
  });

  it("needs a name before it can be accepted", () => {
    renderRow();
    expect(button("Accept and export").disabled).toBe(true);
    fireEvent.change(screen.getByLabelText("Clip name"), { target: { value: "   " } });
    expect(button("Accept and export").disabled).toBe(true);
  });

  it("accepts the moment with the trimmed name and the times in the fields", async () => {
    const { accept, onAccepted } = renderRow();
    fireEvent.change(screen.getByLabelText("Moment end (seconds)"), { target: { value: "18" } });
    fireEvent.change(screen.getByLabelText("Clip name"), { target: { value: "  Cheering  " } });
    fireEvent.click(button("Accept and export"));
    await waitFor(() => expect(onAccepted).toHaveBeenCalledTimes(1));
    expect(accept).toHaveBeenCalledWith("m1", "Cheering", 11, 18);
    expect(onAccepted.mock.calls[0][0].clip.name).toBe("Cheering");
  });

  it("shows why a moment could not be accepted", async () => {
    const { accept } = renderRow();
    accept.mockRejectedValueOnce(new ApiError(409, "moment is already accepted"));
    fireEvent.change(screen.getByLabelText("Clip name"), { target: { value: "Again" } });
    fireEvent.click(button("Accept and export"));
    expect(await screen.findByText("Could not accept: moment is already accepted")).toBeTruthy();
  });

  it("shows an accepted moment without controls", () => {
    renderRow(moment({ status: "accepted", clip_id: "c1" }));
    expect(screen.getByText("Accepted: its clip is in the list below.")).toBeTruthy();
    expect(screen.queryAllByRole("button")).toEqual([]);
  });
});
