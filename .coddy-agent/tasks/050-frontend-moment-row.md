# 050: One candidate moment with play, adjust, dismiss, restore and accept

## Goal
A new component `frontend/src/MomentRow.tsx` shows one candidate moment that the analysis proposed: its rank, its range, its score out of 100 and its reason, with the controls that fit its status. A person can play it, dismiss it, restore it, adjust its start and end and save them, and accept it under a name, which makes the backend export it as a clip. The list that holds the rows comes in the next task.

## Context
- `frontend/src/moments.ts` has the type `Moment` (with `status` `suggested`, `accepted` or `dismissed`), `MomentChange`, `AcceptedMoment`, the functions `updateMoment(momentId, change)` and `acceptMoment(momentId, name, startSeconds, endSeconds)`, and `scoreOutOf100(score)`. `frontend/src/clips.ts` has `formatPosition(seconds)`, which writes `0:11.0`.
- Follow `frontend/src/ClipEditor.tsx` in style: API functions come in as props with the real ones as defaults, so tests pass fakes; a number field ignores what is not a number; errors are shown in a sentence.
- What each status offers (decision 33 in `.coddy-agent/DECISIONS.md`): a suggested moment has every control; a dismissed one only Restore, so the decision can be undone; an accepted one none, because its clip exists. Nothing is exported until a person presses "Accept and export".
- The labels are "Moment start (seconds)", "Moment end (seconds)" and "Clip name", not "Start (seconds)" and "Name": the clip editor in the same panel already uses those, and the tests find fields by their labels.

## Files

### Create `frontend/src/MomentRow.tsx`
In this order.

1. The file comment, exactly:

```typescript
// One candidate moment in the list under the player: what the analysis found and why, and the
// controls with which a person plays, adjusts, dismisses, restores or accepts it.
```

2. Imports: `useState` from `react`; the type `ChangeEvent` from `react`; `formatPosition` from `./clips`; `acceptMoment`, `scoreOutOf100` and `updateMoment` from `./moments`; the types `AcceptedMoment`, `Moment` and `MomentChange` from `./moments`.

3. The props, exactly:

```typescript
/** The props of MomentRow; the real functions from moments.ts are the defaults. */
interface MomentRowProps {
  /** The moment to show. */
  moment: Moment;
  /** Called with a position in seconds when the person wants to see the moment in the player. */
  onPlay: (seconds: number) => void;
  /** Called with the moment as the API returned it after a change was saved. */
  onChanged: (moment: Moment) => void;
  /** Called with the moment and its new clip after the person accepted it. */
  onAccepted: (accepted: AcceptedMoment) => void;
  /** Saves a change; defaults to updateMoment so tests can pass a fake. */
  update?: (momentId: string, change: MomentChange) => Promise<Moment>;
  /** Accepts the moment; defaults to acceptMoment so tests can pass a fake. */
  accept?: (momentId: string, name: string, startSeconds: number, endSeconds: number) => Promise<AcceptedMoment>;
}
```

4. Two helpers, each with a `/** ... */` comment:
- `errorMessage(error: unknown): string`: `error.message` when `error` is an `Error`, otherwise `"unknown error"`.
- `fieldValue(event: ChangeEvent<HTMLInputElement>): number | null`: the field's value trimmed; `null` when it is empty or not a number (`Number.isNaN(Number(value))`); otherwise the number rounded to a tenth (`Math.round(numeric * 10) / 10`) and never below 0 (`Math.max(0, ...)`).

5. The component, `export default function MomentRow(props: MomentRowProps)`, with the comment `/** One candidate moment with its reason, and the controls that fit its status. */` above it.
- Take the props apart with `update = updateMoment` and `accept = acceptMoment` as defaults.
- State, each with a short comment at the end of its line saying what it holds: `start` and `end` (numbers, starting at `moment.start_seconds` and `moment.end_seconds`; they are what the two fields show, and are saved only with "Save times"), `name` (string, starting empty), `busy` (boolean, false), `error` (string or null, null).
- `run(prefix: string, request: () => Promise<void>)`, an async function with a one-line `/** ... */` comment: sets `busy` to true and `error` to null, awaits `request()`, and when it throws sets `error` to `` `${prefix}: ${errorMessage(caught)}` ``; in every case sets `busy` back to false at the end (`finally`).
- `change(what: MomentChange)`: `run("Could not save", ...)` with a request that awaits `update(moment.id, what)`, sets `start` and `end` to the saved moment's `start_seconds` and `end_seconds`, and calls `onChanged(saved)`.
- `onAccept()`: `run("Could not accept", ...)` with a request that calls `onAccepted(await accept(moment.id, name.trim(), start, end))`.
- `timesChanged` is true when `start !== moment.start_seconds || end !== moment.end_seconds`.
- It returns exactly this:

```tsx
  return (
    <li className="moment" data-state={moment.status}>
      <div className="moment-head">
        <span className="moment-title">
          #{moment.rank} {formatPosition(moment.start_seconds)} to {formatPosition(moment.end_seconds)}
        </span>
        <span className="moment-score">Score {scoreOutOf100(moment.score)}</span>
      </div>
      <p className="moment-reason">{moment.reason}</p>
      {moment.status === "accepted" && <p className="moment-state">Accepted: its clip is in the list below.</p>}
      {moment.status === "dismissed" && (
        <div className="moment-actions">
          <span className="moment-state">Dismissed.</span>
          <button type="button" disabled={busy} onClick={() => change({ status: "suggested" })}>Restore</button>
        </div>
      )}
      {moment.status === "suggested" && (
        <>
          <div className="moment-actions">
            <button type="button" onClick={() => onPlay(moment.start_seconds)}>Play</button>
            <button type="button" disabled={busy} onClick={() => change({ status: "dismissed" })}>Dismiss</button>
          </div>
          <div className="moment-marks">
            <label>
              Moment start (seconds)
              <input
                type="number"
                min={0}
                step={0.1}
                value={start}
                onChange={(event) => {
                  const value = fieldValue(event);
                  if (value !== null) setStart(value);
                }}
              />
            </label>
            <label>
              Moment end (seconds)
              <input
                type="number"
                min={0}
                step={0.1}
                value={end}
                onChange={(event) => {
                  const value = fieldValue(event);
                  if (value !== null) setEnd(value);
                }}
              />
            </label>
            <button
              type="button"
              disabled={busy || !timesChanged}
              onClick={() => change({ start_seconds: start, end_seconds: end })}
            >
              Save times
            </button>
          </div>
          <div className="moment-accept">
            <label>
              Clip name
              <input type="text" maxLength={200} value={name} onChange={(event) => setName(event.target.value)} />
            </label>
            <button type="button" disabled={busy || name.trim() === ""} onClick={onAccept}>Accept and export</button>
          </div>
        </>
      )}
      {error !== null && <p className="moment-error">{error}</p>}
    </li>
  );
```

### Change `frontend/src/styles.css`
Add this block at the end of the file, after the last rule, with one empty line before it. Exactly:

```css
/* A candidate moment (MomentRow.tsx) */

.moment {
  padding: 0.5rem 0;
  border-top: 1px solid color-mix(in srgb, currentColor 20%, transparent);
}

.moment-head {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 0.25rem 1rem;
}

.moment-title {
  font-weight: 600;
}

.moment-score,
.moment-state {
  font-size: 0.9rem;
}

.moment-reason {
  margin: 0.25rem 0;
}

.moment-actions,
.moment-marks,
.moment-accept {
  display: flex;
  flex-wrap: wrap;
  align-items: end;
  gap: 0.5rem 1rem;
  margin-top: 0.4rem;
}

.moment-marks label,
.moment-accept label {
  display: flex;
  flex-direction: column;
  font-size: 0.9rem;
}

.moment-marks input {
  width: 6rem;
  font: inherit;
}

.moment-accept input {
  font: inherit;
}

/* A dismissed moment stays in the list, faded, so that it can be restored. */
.moment[data-state="dismissed"] {
  opacity: 0.6;
}

.moment-error {
  color: #cf222e;
}
```

### Create `frontend/src/MomentRow.test.tsx`
Exactly this content:

```tsx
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
```

## Constraints
- TypeScript, React 19, Vitest with Testing Library. No new dependencies.
- Do not create or change any file other than the three named above and your report.
- Lines in the given code may be longer than 110 characters. Keep them as given.

## Settings
- runMinutes: 9
- reason: this machine has no dispatcher, so the supervisor starts the coder in the foreground, and its tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order.

- `docker compose build frontend-test`: exit code 0.
- `docker compose run --rm frontend-test`: exit code 0, and the output contains `115 passed`. (Before this task it reports `104 passed`.)
- `docker compose run --rm frontend-test npm run typecheck`: exit code 0.
- `git grep --no-index -c "A candidate moment (MomentRow.tsx)" -- frontend/src/styles.css`: prints `1`.
