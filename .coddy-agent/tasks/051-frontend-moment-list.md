# 051: The list of candidate moments and their bar on the timeline

## Goal
A new component `frontend/src/MomentList.tsx` shows the candidate moments of one video: where its analysis stands (never analysed, finding, failed, done), a bar over the video's length with a mark for each moment that is not dismissed, and one `MomentRow` per moment. The next task puts it into the video panel.

## Context
- `frontend/src/MomentRow.tsx` shows one moment (props `moment`, `onPlay`, `onChanged`, `onAccepted`, `update`, `accept`). `frontend/src/moments.ts` has `listMoments`, `startAnalysis`, the types `VideoMoments` (with `analysis_status` null, `queued`, `done` or `failed`), `Moment`, `MomentChange` and `AcceptedMoment`.
- Follow `frontend/src/ClipList.tsx` for loading, the error text and polling: load once at the start, and ask again every 3 seconds only while something changes on its own, here a queued analysis.
- What the page offers (decision 33 in `.coddy-agent/DECISIONS.md`): a video that was never analysed (those uploaded before this job) or whose analysis failed gets a button that starts the analysis. A dismissed moment stays in the list, so it can be restored, but leaves the bar.

## Files

### Create `frontend/src/MomentList.tsx`
In this order.

1. The file comment, exactly:

```typescript
// The candidate moments of one video: where its analysis stands, a bar that shows the moments on the
// video's timeline, and one row per moment. It talks to the backend only through the functions passed
// in as props, so the tests can pass fakes.
```

2. Imports: `useCallback`, `useEffect` and `useState` from `react`; `MomentRow` from `./MomentRow`; `listMoments` and `startAnalysis` from `./moments`; the types `AcceptedMoment`, `Moment`, `MomentChange` and `VideoMoments` from `./moments`.

3. The constant and the props, exactly:

```typescript
/** How often the moments are asked again while the analysis is queued or running. */
export const POLL_MILLISECONDS = 3000;

/** The props of MomentList; the real functions from moments.ts are the defaults. */
interface MomentListProps {
  /** The video whose moments are shown. */
  videoId: string;
  /** The video's length in seconds, for placing the moments on the bar. */
  durationSeconds: number;
  /** Called with a position in seconds when the person wants to see a moment in the player. */
  onPlay: (seconds: number) => void;
  /** Called after a moment was accepted, so the page can show the new clip. */
  onAccepted?: (accepted: AcceptedMoment) => void;
  /** Fetches the moments; defaults to listMoments. */
  list?: (videoId: string) => Promise<VideoMoments>;
  /** Starts an analysis; defaults to startAnalysis. */
  start?: (videoId: string) => Promise<void>;
  /** Handed on to each row; defaults to the row's own. */
  update?: (momentId: string, change: MomentChange) => Promise<Moment>;
  /** Handed on to each row; defaults to the row's own. */
  accept?: (momentId: string, name: string, startSeconds: number, endSeconds: number) => Promise<AcceptedMoment>;
}
```

4. Two helpers, each with a `/** ... */` comment:
- `errorMessage(error: unknown): string`: `error.message` when `error` is an `Error`, otherwise `"unknown error"`.
- `percent(seconds: number, durationSeconds: number): number`: 0 when `durationSeconds <= 0`; otherwise `seconds / durationSeconds * 100`, kept between 0 and 100.

5. The component, `export default function MomentList(props: MomentListProps)`, with the comment `/** The candidate moments of one video, with the state of its analysis and a bar over its timeline. */` above it.
- Take the props apart with `list = listMoments` and `start = startAnalysis` as defaults; `update` and `accept` have no default here (each row has its own).
- State, each with a short comment at the end of its line: `data` (`VideoMoments | null`, null), `loadError` (string or null), `startError` (string or null).
- `refresh`, a `useCallback` over `[list, videoId]`: `setData(await list(videoId))` and `setLoadError(null)`; when it throws, `setLoadError(errorMessage(error))`.
- An effect over `[refresh]` that calls `refresh()`.
- `const queued = data?.analysis_status === "queued";` with the comment `// Only a queued analysis changes on its own, so only it buys a poll.` above it, and an effect over `[queued, refresh]` that does nothing when not `queued`, and otherwise calls `refresh` every `POLL_MILLISECONDS` and clears the interval on cleanup.
- `onStart`, async: `setStartError(null)`; `await start(videoId)`, and when it throws `setStartError(errorMessage(error))`; then, in both cases, `await refresh()`.
- `replace(changed: Moment)`, with the comment `/** Put the moment as the server returned it in place of the one with the same id. */`: `setData` with a function that returns the current value unchanged when it is null, and otherwise a copy whose `items` have `changed` in place of the item with the same `id`.
- Then exactly this (the line that computes `shown`, and what the component returns):

```tsx
  const shown = data?.items.filter((moment) => moment.status !== "dismissed") ?? [];

  return (
    <section className="moment-list">
      <h4>Suggested moments</h4>
      {loadError !== null && <p className="load-error">The moments could not be loaded: {loadError}</p>}
      {data === null && loadError === null && <p>Loading...</p>}
      {data !== null && data.analysis_status === null && (
        <p>
          This video has not been searched for moments yet.{" "}
          <button type="button" onClick={onStart}>Find moments</button>
        </p>
      )}
      {queued && <p>Finding moments... This takes about a quarter of the video's length.</p>}
      {data !== null && data.analysis_status === "failed" && (
        <p className="load-error">
          Finding moments failed: {data.analysis_error ?? "unknown error"}{" "}
          <button type="button" onClick={onStart}>Try again</button>
        </p>
      )}
      {startError !== null && <p className="load-error">Could not start: {startError}</p>}
      {data !== null && data.analysis_status === "done" && data.items.length === 0 && <p>No moments found in this video.</p>}
      {data !== null && data.items.length > 0 && (
        <>
          {/* Inline styles place each moment on the bar, as the clip editor's bar does. */}
          <div className="moment-bar">
            {shown.map((moment) => (
              <button
                key={moment.id}
                type="button"
                className="moment-mark"
                data-state={moment.status}
                aria-label={`Play moment ${moment.rank}`}
                style={{
                  left: `${percent(moment.start_seconds, durationSeconds)}%`,
                  width: `${percent(moment.end_seconds - moment.start_seconds, durationSeconds)}%`,
                }}
                onClick={() => onPlay(moment.start_seconds)}
              />
            ))}
          </div>
          <ul>
            {data.items.map((moment) => (
              <MomentRow
                key={moment.id}
                moment={moment}
                onPlay={onPlay}
                onChanged={replace}
                onAccepted={(accepted) => {
                  replace(accepted.moment);
                  onAccepted?.(accepted);
                }}
                update={update}
                accept={accept}
              />
            ))}
          </ul>
        </>
      )}
    </section>
  );
```

### Change `frontend/src/styles.css`
Add this block at the end of the file, after the last rule, with one empty line before it. Exactly:

```css
/* Candidate moments of a video (MomentList.tsx) */

.moment-list {
  margin-top: 1rem;
  padding-top: 0.5rem;
  border-top: 1px solid color-mix(in srgb, currentColor 20%, transparent);
}

.moment-list h4 {
  margin: 0.5rem 0;
}

.moment-list ul {
  list-style: none;
  margin: 0;
  padding: 0;
}

/* The bar stands for the whole video; each coloured mark is a moment, and pressing it plays the moment. */
.moment-bar {
  position: relative;
  height: 0.8rem;
  margin: 0.5rem 0;
  border-radius: 0.4rem;
  background: color-mix(in srgb, currentColor 15%, transparent);
}

/* Two classes, so that this wins over the margin of ".player button". */
.moment-bar .moment-mark {
  position: absolute;
  top: 0;
  bottom: 0;
  min-width: 0.4rem;
  margin: 0;
  padding: 0;
  border: none;
  border-radius: 0.4rem;
  background: #bf8700;
  cursor: pointer;
}

/* An accepted moment keeps its place on the bar, in the colour of a clip. */
.moment-bar .moment-mark[data-state="accepted"] {
  background: #1a7f37;
}
```

### Create `frontend/src/MomentList.test.tsx`
Exactly this content:

```tsx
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
```

## Constraints
- TypeScript, React 19, Vitest with Testing Library. No new dependencies.
- Do not create or change any file other than the three named above and your report. In particular do not change `MomentRow.tsx` or `VideoPanel.tsx`.
- Lines in the given code may be longer than 110 characters. Keep them as given.

## Settings
- runMinutes: 9
- reason: this machine has no dispatcher, so the supervisor starts the coder in the foreground, and its tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order.

- `docker compose build frontend-test`: exit code 0.
- `docker compose run --rm frontend-test`: exit code 0, and the output contains `126 passed`. (Before this task it reports `115 passed`.)
- `docker compose run --rm frontend-test npm run typecheck`: exit code 0.
- `git grep --no-index -c "Candidate moments of a video (MomentList.tsx)" -- frontend/src/styles.css`: prints `1`.
