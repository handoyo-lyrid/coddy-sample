// One candidate moment in the list under the player: what the analysis found and why, and the
// controls with which a person plays, adjusts, dismisses, restores or accepts it.

import { useState } from "react";
import type { ChangeEvent } from "react";

import { formatPosition } from "./clips";
import { acceptMoment, scoreOutOf100, updateMoment } from "./moments";
import type { AcceptedMoment, Moment, MomentChange } from "./moments";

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

/** Turn a caught value into a sentence for the person; an unknown error says "unknown error". */
function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "unknown error";
}

/** Turn a number field's value into a number rounded to a tenth, or null when it is not a number. */
function fieldValue(event: ChangeEvent<HTMLInputElement>): number | null {
  const value = event.target.value.trim();
  if (value === "") return null;
  const numeric = Number(value);
  if (Number.isNaN(numeric)) return null;
  return Math.max(0, Math.round(numeric * 10) / 10);
}

/** One candidate moment with its reason, and the controls that fit its status. */
export default function MomentRow(props: MomentRowProps) {
  const { moment, onPlay, onChanged, onAccepted, update = updateMoment, accept = acceptMoment } = props;
  const [start, setStart] = useState(moment.start_seconds); // what the start field shows, saved only with "Save times"
  const [end, setEnd] = useState(moment.end_seconds); // what the end field shows, saved only with "Save times"
  const [name, setName] = useState(""); // what the clip will be called
  const [busy, setBusy] = useState(false); // whether an API call is in flight
  const [error, setError] = useState<string | null>(null); // why the last API call failed

  /** Run one API call, reporting its failure in words and never letting it escape. */
  async function run(prefix: string, request: () => Promise<void>) {
    setBusy(true);
    setError(null);
    try {
      await request();
    } catch (caught) {
      setError(`${prefix}: ${errorMessage(caught)}`);
    } finally {
      setBusy(false);
    }
  }

  /** Save a change, then show the saved moment and hand it to the caller. */
  const change = async (what: MomentChange) => {
    await run("Could not save", async () => {
      const saved = await update(moment.id, what);
      setStart(saved.start_seconds);
      setEnd(saved.end_seconds);
      onChanged(saved);
    });
  };

  /** Accept the moment with the name and the times in the fields. */
  const onAccept = async () => {
    await run("Could not accept", async () => {
      onAccepted(await accept(moment.id, name.trim(), start, end));
    });
  };

  const timesChanged = start !== moment.start_seconds || end !== moment.end_seconds;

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
}
