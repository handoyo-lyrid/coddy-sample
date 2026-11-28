// The panel for one video: the player, the moments the analysis suggests, the editor that cuts clips
// out of it, and the clips made so far.

import { useRef, useState } from "react";

import ClipEditor from "./ClipEditor";
import ClipList from "./ClipList";
import MomentList from "./MomentList";
import type { Clip, ClipPage, NewClip } from "./clips";
import type { AcceptedMoment, Moment, MomentChange, VideoMoments } from "./moments";
import type { Video } from "./videos";

/** The props of VideoPanel; the real functions from clips.ts and moments.ts are the defaults. */
interface VideoPanelProps {
  /** The video to show. It is ready, so it has a preview. */
  video: Video;
  /** Called when the person presses Close. */
  onClose: () => void;
  /** Where the player starts, in seconds, when a search opened the panel; the start of the video otherwise. */
  startAt?: number;
  /** Sends a new clip to the API; handed on to the editor; tests pass a fake. */
  createClip?: (clip: NewClip) => Promise<Clip>;
  /** Fetches the video's clips; handed on to the list; tests pass a fake. */
  listClips?: (videoId: string) => Promise<ClipPage>;
  /** Fetches the video's moments; handed on to the moment list; tests pass a fake. */
  listMoments?: (videoId: string) => Promise<VideoMoments>;
  /** Starts the video's analysis; handed on to the moment list; tests pass a fake. */
  startAnalysis?: (videoId: string) => Promise<void>;
  /** Saves a change to a moment; handed on to the moment list; tests pass a fake. */
  updateMoment?: (momentId: string, change: MomentChange) => Promise<Moment>;
  /** Accepts a moment; handed on to the moment list; tests pass a fake. */
  acceptMoment?: (momentId: string, name: string, startSeconds: number, endSeconds: number) => Promise<AcceptedMoment>;
}

/**
 * The panel for one video. It plays the preview, not the original, on purpose: the preview has the
 * same length as the original, so a position in it is a position in the original, and clips are
 * cut from the original.
 */
export default function VideoPanel(props: VideoPanelProps) {
  const { video, onClose, startAt, createClip, listClips, listMoments, startAnalysis, updateMoment, acceptMoment } = props;
  const player = useRef<HTMLVideoElement>(null); // the editor asks the player where it is, and the ref is how the panel reaches the player
  const [made, setMade] = useState(0); // counts the clips made in this panel; the list loads again whenever it changes

  /** Move the player to a position in seconds and start playing there. */
  const playFrom = (seconds: number) => {
    const element = player.current;
    if (element === null) return;
    element.currentTime = seconds;
    // A browser may refuse to start playing on its own; the person can still press play, so the refusal is ignored.
    element.play()?.catch(() => {});
  };

  return (
    <div className="player">
      <h3>{video.filename}</h3>
      {/* A position can only be set once the browser knows the video's length, hence onLoadedMetadata. */}
      <video
        ref={player}
        controls
        src={video.preview_url ?? undefined}
        poster={video.thumbnail_url ?? undefined}
        onLoadedMetadata={(event) => {
          if (startAt !== undefined) event.currentTarget.currentTime = startAt;
        }}
      />
      <button type="button" onClick={onClose}>
        Close
      </button>
      <MomentList
        videoId={video.id}
        durationSeconds={video.duration_seconds ?? 0}
        onPlay={playFrom}
        onAccepted={() => setMade((count) => count + 1)}
        list={listMoments}
        start={startAnalysis}
        update={updateMoment}
        accept={acceptMoment}
      />
      <ClipEditor
        video={video}
        getPosition={() => player.current?.currentTime ?? 0}
        onCreated={() => setMade((count) => count + 1)}
        create={createClip}
      />
      <ClipList videoId={video.id} reloadKey={made} list={listClips} />
    </div>
  );
}
