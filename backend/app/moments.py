"""Turns the signals read from a video into ranked candidate moments, each with a plain-language reason.

Everything here is a pure function of its arguments: no database, no files, no ffmpeg. The rules and
their reasons are decision 29 in `.coddy-agent/DECISIONS.md`.
"""
import statistics
from collections.abc import Callable
from dataclasses import dataclass

from app.signals import WINDOW_SECONDS, SceneChange, SoundWindow
from app.speech import SpeechSegment

# A window is loud when it is at least this many dB above the video's median level.
LOUD_ABOVE_MEDIAN_DB = 10.0
# A loud run this many dB above the median has the full strength of 1.
LOUD_FULL_STRENGTH_DB = 20.0
# A window can be crowd-like when it is at least this many dB above the median and its spectral
# flatness is at least CROWD_MIN_FLATNESS: crowds are noise-like, speech, music and tones are not.
CROWD_ABOVE_MEDIAN_DB = 6.0
CROWD_MIN_FLATNESS = 0.05
CROWD_STRENGTH = 0.8
# Sound quieter than this is never loud or crowd-like, so a nearly silent video yields nothing.
MIN_LEVEL_DB = -45.0
# Loud or crowd-like windows are joined into one run across gaps of up to this many seconds, and a
# run shorter than MIN_RUN_SECONDS is ignored.
JOIN_GAP_SECONDS = 1.0
MIN_RUN_SECONDS = 1.0
# Speech: a segment needs at least this many words to count, and segments are joined across gaps
# of up to SPEECH_JOIN_GAP_SECONDS.
SPEECH_MIN_WORDS = 3
SPEECH_JOIN_GAP_SECONDS = 1.5
SPEECH_STRENGTH = 0.4
EXCLAIMED_SPEECH_STRENGTH = 0.6
# At most this many characters of speech are quoted in a reason.
MAX_QUOTE_CHARS = 80
# A scene change is an event from the cut to this many seconds later.
SCENE_SECONDS = 4.0
SCENE_STRENGTH = 0.2
# The order of the kinds when two have the same strength in one candidate's reason.
KIND_ORDER = ("loud", "crowd", "speech", "scene")


@dataclass(frozen=True)
class Event:
    """Something in the video worth pointing at.

    kind is "loud", "crowd", "speech" or "scene". start_seconds and end_seconds are where it is in
    the video. strength, from 0 to 1, is how much it counts. detail is the sentence that explains it
    in a candidate's reason, such as "A new scene starts.".
    """

    kind: str
    start_seconds: float
    end_seconds: float
    strength: float
    detail: str


def window_runs(windows: list[SoundWindow], keep: Callable[[SoundWindow], bool]) -> list[tuple[float, float, list[SoundWindow]]]:
    """Group the windows that keep accepts into runs, in the order given.

    A kept window joins the run before it when it starts no more than JOIN_GAP_SECONDS after that
    run ends; otherwise it starts a new run. Runs shorter than MIN_RUN_SECONDS are dropped. Returns
    (start, end, windows) tuples.
    """
    runs: list[list] = []
    for window in windows:
        if not keep(window):
            continue
        end = window.start_seconds + WINDOW_SECONDS
        if runs and window.start_seconds - runs[-1][1] <= JOIN_GAP_SECONDS:
            runs[-1][1] = end
            runs[-1][2].append(window)
        else:
            runs.append([window.start_seconds, end, [window]])
    return [(start, end, run) for start, end, run in runs if end - start >= MIN_RUN_SECONDS]


def loud_events(windows: list[SoundWindow]) -> list[Event]:
    """Return one loud event per run of windows.

    A window is loud when it is at least LOUD_ABOVE_MEDIAN_DB above the video's median level and at
    least MIN_LEVEL_DB. strength is the run's loudest window above the median, divided by
    LOUD_FULL_STRENGTH_DB, at most 1.
    """
    if not windows:
        return []
    median = statistics.median(window.level_db for window in windows)

    def is_loud(window: SoundWindow) -> bool:
        """True when the window is at least LOUD_ABOVE_MEDIAN_DB above the median and above MIN_LEVEL_DB."""
        return window.level_db >= median + LOUD_ABOVE_MEDIAN_DB and window.level_db >= MIN_LEVEL_DB

    events = []
    for start, end, run in window_runs(windows, is_loud):
        above = max(window.level_db for window in run) - median
        events.append(
            Event(
                kind="loud",
                start_seconds=start,
                end_seconds=end,
                strength=min(1.0, above / LOUD_FULL_STRENGTH_DB),
                detail=f"Loud: {above:.0f} dB louder than the rest of the video.",
            )
        )
    return events


def crowd_events(windows: list[SoundWindow]) -> list[Event]:
    """Return one crowd event per run of crowd-like windows.

    A window is crowd-like when it is at least CROWD_ABOVE_MEDIAN_DB above the video's median
    level, at least MIN_LEVEL_DB, and its spectral flatness is at least CROWD_MIN_FLATNESS.
    Strength is always CROWD_STRENGTH.
    """
    if not windows:
        return []
    median = statistics.median(window.level_db for window in windows)

    def is_crowd(window: SoundWindow) -> bool:
        """True when the window is above the crowd threshold, not too quiet and noise-like."""
        return (
            window.level_db >= median + CROWD_ABOVE_MEDIAN_DB
            and window.level_db >= MIN_LEVEL_DB
            and window.flatness >= CROWD_MIN_FLATNESS
        )

    return [
        Event(
            kind="crowd",
            start_seconds=start,
            end_seconds=end,
            strength=CROWD_STRENGTH,
            detail="Sounds like cheering, applause or laughter.",
        )
        for start, end, _run in window_runs(windows, is_crowd)
    ]


def quote(text: str) -> str:
    """Return text unchanged when it has at most MAX_QUOTE_CHARS characters.

    Otherwise return the first MAX_QUOTE_CHARS - 3 characters, right-trimmed, with three full
    stops added, so the quote never exceeds MAX_QUOTE_CHARS.
    """
    if len(text) <= MAX_QUOTE_CHARS:
        return text
    return text[: MAX_QUOTE_CHARS - 3].rstrip() + "..."


def speech_events(segments: list[SpeechSegment]) -> list[Event]:
    """Return one speech event per stretch of segments of at least SPEECH_MIN_WORDS words.

    Segments shorter than SPEECH_MIN_WORDS words are dropped. A segment joins the stretch before it
    when it starts no more than SPEECH_JOIN_GAP_SECONDS after that stretch's last segment ends. An
    exclamation mark in the stretch's text makes it count more.
    """
    kept = [segment for segment in segments if len(segment.text.split()) >= SPEECH_MIN_WORDS]
    stretches: list[list[SpeechSegment]] = []
    for segment in kept:
        if stretches and segment.start_seconds - stretches[-1][-1].end_seconds <= SPEECH_JOIN_GAP_SECONDS:
            stretches[-1].append(segment)
        else:
            stretches.append([segment])
    events = []
    for stretch in stretches:
        text = " ".join(segment.text for segment in stretch)
        events.append(
            Event(
                kind="speech",
                start_seconds=stretch[0].start_seconds,
                end_seconds=stretch[-1].end_seconds,
                strength=EXCLAIMED_SPEECH_STRENGTH if "!" in text else SPEECH_STRENGTH,
                detail=f'Someone says: "{quote(text)}"',
            )
        )
    return events


def scene_events(changes: list[SceneChange], duration_seconds: float) -> list[Event]:
    """Return one scene event per change, from the cut to SCENE_SECONDS later.

    The event stops at the end of the video. A change too close to the end, whose event would not
    reach past the cut, is skipped.
    """
    events = []
    for change in changes:
        end = min(change.at_seconds + SCENE_SECONDS, duration_seconds)
        if end <= change.at_seconds:
            continue
        events.append(
            Event(
                kind="scene",
                start_seconds=change.at_seconds,
                end_seconds=end,
                strength=SCENE_STRENGTH,
                detail="A new scene starts.",
            )
        )
    return events


def find_events(
    windows: list[SoundWindow],
    changes: list[SceneChange],
    segments: list[SpeechSegment],
    duration_seconds: float,
) -> list[Event]:
    """Return everything every signal finds, sorted by start and then by kind.

    Events with the same start sort by KIND_ORDER, so the order never depends on which signal
    was read first.
    """
    events = (
        loud_events(windows)
        + crowd_events(windows)
        + speech_events(segments)
        + scene_events(changes, duration_seconds)
    )
    return sorted(events, key=lambda event: (event.start_seconds, KIND_ORDER.index(event.kind)))


# Events are grouped into one candidate when one starts at most this many seconds after the group ends.
GROUP_GAP_SECONDS = 1.0
# A candidate starts this many seconds before its first event and ends this many after its last.
PAD_SECONDS = 1.0
# A candidate is at least MIN_CANDIDATE_SECONDS and at most MAX_CANDIDATE_SECONDS long, as far as the
# video allows: shorter is too short to share, longer is no longer a moment.
MIN_CANDIDATE_SECONDS = 3.0
MAX_CANDIDATE_SECONDS = 30.0
# At most this many candidates are proposed for one video.
MAX_CANDIDATES = 12


@dataclass(frozen=True)
class Candidate:
    """A proposed moment: where it starts and ends, its score from 0 to 1, the reason shown to a
    person, and the events it was built from, ordered by start."""

    start_seconds: float
    end_seconds: float
    score: float
    reason: str
    events: tuple[Event, ...]


def group_events(events: list[Event]) -> list[list[Event]]:
    """Return the events grouped into one list per nearby run, in order of the groups.

    Events are sorted by (start_seconds, KIND_ORDER) first. An event joins the current group when
    it starts no more than GROUP_GAP_SECONDS after the group's end; otherwise it starts a new
    group. The group's end is the latest end_seconds of its events, so a long event keeps its group
    open for later events.
    """
    sorted_events = sorted(events, key=lambda event: (event.start_seconds, KIND_ORDER.index(event.kind)))
    groups: list[list[Event]] = []
    group_end = 0.0
    for event in sorted_events:
        if groups and event.start_seconds <= group_end + GROUP_GAP_SECONDS:
            groups[-1].append(event)
            group_end = max(group_end, event.end_seconds)
        else:
            groups.append([event])
            group_end = event.end_seconds
    return groups


def place(centre: float, length: float, lower: float, upper: float) -> tuple[float, float]:
    """Return the span of length centred on centre, kept inside lower..upper.

    When the span would go below lower it starts at lower; when it would pass upper it ends at
    upper; when it does not fit between lower and upper it is the whole span.
    """
    start = centre - length / 2
    end = start + length
    if start < lower:
        start, end = lower, lower + length
    if end > upper:
        start, end = upper - length, upper
    return (max(lower, start), end)


def score_of(events: list[Event]) -> float:
    """Return the score from 0 to 1 of one group of events.

    Each kind present multiplies the remaining weight by 1 minus the strongest event of that kind,
    so different signals together count more than one alone and repeats of one signal count once.
    """
    remaining = 1.0
    for kind in KIND_ORDER:
        strongest = max((event.strength for event in events if event.kind == kind), default=None)
        if strongest is not None:
            remaining *= 1.0 - strongest
    return round(1.0 - remaining, 3)


def reason_of(events: list[Event]) -> str:
    """Return the reason shown for one candidate: one sentence per kind present.

    The strongest event of each kind is used, the first of equally strong ones; the sentences are
    ordered strongest first, with kinds of equal strength in KIND_ORDER and joined with one space.
    """
    strongest_by_kind: dict[str, Event] = {}
    for event in events:
        current = strongest_by_kind.get(event.kind)
        if current is None or event.strength > current.strength:
            strongest_by_kind[event.kind] = event
    chosen = sorted(
        strongest_by_kind.values(),
        key=lambda event: (-event.strength, KIND_ORDER.index(event.kind)),
    )
    return " ".join(event.detail for event in chosen)


def candidate_of(group: list[Event], duration_seconds: float) -> Candidate:
    """Return the candidate built from one group of events.

    The span starts PAD_SECONDS before the group's first event and ends PAD_SECONDS after its
    last, kept inside the video. Shorter than MIN_CANDIDATE_SECONDS it is widened to that length
    around its middle; longer than MAX_CANDIDATE_SECONDS it is cut to that length around the middle
    of its strongest event, staying inside the padded span.
    """
    start = max(0.0, min(event.start_seconds for event in group) - PAD_SECONDS)
    end = min(duration_seconds, max(event.end_seconds for event in group) + PAD_SECONDS)
    if end - start < MIN_CANDIDATE_SECONDS:
        start, end = place((start + end) / 2, MIN_CANDIDATE_SECONDS, 0.0, duration_seconds)
    elif end - start > MAX_CANDIDATE_SECONDS:
        strongest = max(group, key=lambda event: event.strength)
        middle = (strongest.start_seconds + strongest.end_seconds) / 2
        start, end = place(middle, MAX_CANDIDATE_SECONDS, start, end)
    return Candidate(
        start_seconds=round(start, 2),
        end_seconds=round(end, 2),
        score=score_of(group),
        reason=reason_of(group),
        events=tuple(group),
    )


def build_candidates(events: list[Event], duration_seconds: float) -> list[Candidate]:
    """Return the proposed candidates for a video, ranked by score then by start, at most MAX_CANDIDATES.

    One candidate is built per group of nearby events. Returns an empty list when the video has no
    length.
    """
    if duration_seconds <= 0:
        return []
    candidates = [candidate_of(group, duration_seconds) for group in group_events(events)]
    candidates.sort(key=lambda candidate: (-candidate.score, candidate.start_seconds))
    return candidates[:MAX_CANDIDATES]
