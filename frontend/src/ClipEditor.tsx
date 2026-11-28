// The clip editor: under a playing video a person marks where a clip starts and where it ends,
// gives it a name, and sends it off for export.

import { useState } from "react";
import type { ChangeEvent } from "react";

import { createClip, formatPosition } from "./clips";
import type { Clip, NewClip } from "./clips";
import type { Video } from "./videos";

/** The shortest clip the backend will accept, in seconds. */
export const MIN_CLIP_SECONDS = 0.5;

/** The props of ClipEditor; the real createClip is the default for create. */
interface ClipEditorProps {
  /** The video the clip is cut from. It is ready, so its length is known. */
  video: Video;
  /** Where the player is right now, in seconds. */
  getPosition: () => number;
  /** Called with the new clip once the API has accepted it. */
  onCreated: (clip: Clip) => void;
  /** Sends the clip to the API; defaults to createClip so tests can pass a fake. */
  create?: (clip: NewClip) => Promise<Clip>;
}

/**
 * Round a position to a tenth of a second, keeping it inside the video.
 *
 * A tenth is what the fields can show, so the marks never carry a finer rounding.
 */
function toMark(seconds: number, length: number): number {
  return Math.min(length, Math.max(0, Math.round(seconds * 10) / 10));
}

/**
 * What still keeps the clip from being exported, in words for the person, or null when it can go.
 *
 * A short clip is reported before a missing name: the marks are what a person works on first.
 */
function problemWith(name: string, start: number, end: number): string | null {
  if (end - start < MIN_CLIP_SECONDS) return "A clip must be at least half a second long.";
  if (name.trim() === "") return "Give the clip a name.";
  return null;
}

/** The clip editor: mark a range in the video, name it, and export it. */
export default function ClipEditor(props: ClipEditorProps) {
  const { video, getPosition, onCreated, create = createClip } = props;
  const length = video.duration_seconds ?? 0;
  const [start, setStart] = useState(0);
  const [end, setEnd] = useState(length);
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const problem = problemWith(name, start, end);

  const onFieldChange = (setter: (mark: number) => void) => (event: ChangeEvent<HTMLInputElement>) => {
    const value = event.target.value.trim();
    // An empty field or something that is not a number is left alone: the mark stays as it was.
    if (value === "") return;
    const numeric = Number(value);
    if (Number.isNaN(numeric)) return;
    setter(toMark(numeric, length));
  };

  const onExport = async () => {
    setBusy(true);
    setError(null);
    try {
      const clip = await create({ video_id: video.id, name: name.trim(), start_seconds: start, end_seconds: end });
      // The name goes away so the next clip starts empty, but the marks stay: the next clip is often nearby.
      setName("");
      onCreated(clip);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "unknown error");
    } finally {
      setBusy(false);
    }
  };

  const leftPercent = length > 0 ? (start / length) * 100 : 0;
  const widthPercent = length > 0 ? Math.max(0, ((end - start) / length) * 100) : 0;

  return (
    <section className="clip-editor">
      <h4>New clip</h4>
      {/* The only inline style in the app: the range grows and moves with the marks. */}
      <div className="clip-bar">
        <div className="clip-bar-range" style={{ left: `${leftPercent}%`, width: `${widthPercent}%` }} />
      </div>
      <p className="clip-range">{formatPosition(start)} to {formatPosition(end)} ({Math.max(0, end - start).toFixed(1)} seconds)</p>
      <div className="clip-marks">
        <label>
          Start (seconds)
          <input type="number" min={0} max={length} step={0.1} value={start} onChange={onFieldChange(setStart)} />
        </label>
        <button type="button" onClick={() => setStart(toMark(getPosition(), length))}>Set start</button>
        <label>
          End (seconds)
          <input type="number" min={0} max={length} step={0.1} value={end} onChange={onFieldChange(setEnd)} />
        </label>
        <button type="button" onClick={() => setEnd(toMark(getPosition(), length))}>Set end</button>
      </div>
      <label className="clip-name">
        Name
        <input type="text" maxLength={200} value={name} onChange={(event) => setName(event.target.value)} />
      </label>
      <button type="button" onClick={onExport} disabled={busy || problem !== null}>Export clip</button>
      {problem !== null && <p className="clip-hint">{problem}</p>}
      {error !== null && <p className="clip-error">Export failed: {error}</p>}
    </section>
  );
}
