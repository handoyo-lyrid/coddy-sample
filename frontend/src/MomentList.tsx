// The candidate moments of one video: where its analysis stands, a bar that shows the moments on the
// video's timeline, and one row per moment. It talks to the backend only through the functions passed
// in as props, so the tests can pass fakes.

import { useCallback, useEffect, useState } from "react";

import MomentRow from "./MomentRow";
import { listMoments, startAnalysis } from "./moments";
import type { AcceptedMoment, Moment, MomentChange, VideoMoments } from "./moments";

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

/** Turn a caught value into a sentence for the person; an unknown error says "unknown error". */
function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "unknown error";
}

/** Turn a time into a percentage of the video, clamped between 0 and 100; 0 when the length is unknown. */
function percent(seconds: number, durationSeconds: number): number {
  if (durationSeconds <= 0) return 0;
  return Math.min(100, Math.max(0, (seconds / durationSeconds) * 100));
}

/** The candidate moments of one video, with the state of its analysis and a bar over its timeline. */
export default function MomentList(props: MomentListProps) {
  const { videoId, durationSeconds, onPlay, onAccepted, list = listMoments, start = startAnalysis, update, accept } = props;
  const [data, setData] = useState<VideoMoments | null>(null); // the moments as the server returned them
  const [loadError, setLoadError] = useState<string | null>(null); // why the last load failed
  const [startError, setStartError] = useState<string | null>(null); // why the last start failed

  const refresh = useCallback(async () => {
    try {
      const result = await list(videoId);
      setData(result);
      setLoadError(null);
    } catch (error) {
      setLoadError(errorMessage(error));
    }
  }, [list, videoId]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  // Only a queued analysis changes on its own, so only it buys a poll.
  const queued = data?.analysis_status === "queued";

  useEffect(() => {
    if (!queued) return;
    const interval = setInterval(refresh, POLL_MILLISECONDS);
    return () => clearInterval(interval);
  }, [queued, refresh]);

  /** Ask the backend to analyse the video, then show where the analysis stands. */
  const onStart = async () => {
    setStartError(null);
    try {
      await start(videoId);
    } catch (error) {
      setStartError(errorMessage(error));
    }
    await refresh();
  };

  /** Put the moment as the server returned it in place of the one with the same id. */
  const replace = (changed: Moment) => {
    setData((current) => {
      if (current === null) return current;
      return { ...current, items: current.items.map((item) => (item.id === changed.id ? changed : item)) };
    });
  };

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
}
