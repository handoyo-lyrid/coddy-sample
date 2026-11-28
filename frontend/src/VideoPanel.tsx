// The panel for one video: the player, the editor that cuts clips out of it, and the clips made so far.

import { useRef, useState } from "react";

import ClipEditor from "./ClipEditor";
import ClipList from "./ClipList";
import type { Clip, ClipPage, NewClip } from "./clips";
import type { Video } from "./videos";

/** The props of VideoPanel; the real functions from clips.ts are the defaults. */
interface VideoPanelProps {
  /** The video to show. It is ready, so it has a preview. */
  video: Video;
  /** Called when the person presses Close. */
  onClose: () => void;
  /** Sends a new clip to the API; handed on to the editor; tests pass a fake. */
  createClip?: (clip: NewClip) => Promise<Clip>;
  /** Fetches the video's clips; handed on to the list; tests pass a fake. */
  listClips?: (videoId: string) => Promise<ClipPage>;
}

/**
 * The panel for one video. It plays the preview, not the original, on purpose: the preview has the
 * same length as the original, so a position in it is a position in the original, and clips are
 * cut from the original.
 */
export default function VideoPanel({ video, onClose, createClip, listClips }: VideoPanelProps) {
  const player = useRef<HTMLVideoElement>(null); // the editor asks the player where it is, and the ref is how the panel reaches the player
  const [made, setMade] = useState(0); // counts the clips made in this panel; the list loads again whenever it changes

  return (
    <div className="player">
      <h3>{video.filename}</h3>
      <video ref={player} controls src={video.preview_url ?? undefined} poster={video.thumbnail_url ?? undefined} />
      <button type="button" onClick={onClose}>
        Close
      </button>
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
