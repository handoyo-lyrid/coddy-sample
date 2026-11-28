# 044: Turn the signals of a video into events

## Goal
A new module `backend/app/moments.py` starts with the first half of the moment finder: pure functions that turn the three signals read from a video (sound windows, scene changes, speech segments) into events, each with a kind, a span, a strength and a sentence that explains it. A later task groups the events into ranked candidates in the same module. Nothing calls it yet.

## Context
- The inputs already exist. `SoundWindow(start_seconds, level_db, flatness)`, `SceneChange(at_seconds, score)` and `WINDOW_SECONDS` (0.5) are in `backend/app/signals.py`; `SpeechSegment(start_seconds, end_seconds, text)` is in `backend/app/speech.py`. A sound window covers `start_seconds` up to `start_seconds + WINDOW_SECONDS`.
- Everything in this module is a pure function: no database, no files, no ffmpeg, no model. That is what makes the rules testable with exact numbers.
- The rules are decided (decision 29 in `.coddy-agent/DECISIONS.md`); this spec gives every threshold. Do not add, change or leave out a rule.
- "The median level" is the median of `level_db` over all windows of the video (`statistics.median`). Thresholds are relative to it, so a windy beach and a quiet room both have their own normal.

## Files

### Create `backend/app/moments.py`
In this order.

1. The module docstring, the imports and the constants, exactly:

```python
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
```

2. The dataclass, exactly:

```python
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
```

3. Seven functions. Each needs a docstring in the project's style (`.coddy-agent/CODER-GUIDE.md`, "Documentation style") that says what it returns and the rule it applies. A function defined inside another function also needs a one-line docstring (the documentation test checks every function).

- `window_runs(windows: list[SoundWindow], keep: Callable[[SoundWindow], bool]) -> list[tuple[float, float, list[SoundWindow]]]`
  Groups the windows that `keep` accepts into runs, in the order given. Go through the windows; skip those `keep` rejects. A kept window ends at `window.start_seconds + WINDOW_SECONDS`. If there is a run already and `window.start_seconds - <that run's end> <= JOIN_GAP_SECONDS`, the window joins it: the run's end becomes the window's end and the window is added to the run's list. Otherwise the window starts a new run `(window.start_seconds, window end, [window])`. At the end, return only the runs with `end - start >= MIN_RUN_SECONDS`, as `(start, end, windows)` tuples.
  Examples: kept windows at 2.0, 2.5, 4.0, 4.5 (each half a second) are one run (2.0, 5.0) with four windows, because the gap from 3.0 to 4.0 is one second. Kept windows at 2.0, 2.5, 4.5, 5.0 are two runs (2.0, 3.0) and (4.5, 5.5). A lone kept window at 10.0 is a run of half a second and is dropped.
- `loud_events(windows: list[SoundWindow]) -> list[Event]`
  Return `[]` for no windows. Otherwise take the median level. Define, inside the function, `is_loud(window)`: true when `window.level_db >= median + LOUD_ABOVE_MEDIAN_DB` and `window.level_db >= MIN_LEVEL_DB`. For each run from `window_runs(windows, is_loud)`, let `above` be the run's highest `level_db` minus the median, and make
  `Event(kind="loud", start_seconds=start, end_seconds=end, strength=min(1.0, above / LOUD_FULL_STRENGTH_DB), detail=f"Loud: {above:.0f} dB louder than the rest of the video.")`.
- `crowd_events(windows: list[SoundWindow]) -> list[Event]`
  Return `[]` for no windows. Otherwise take the median level. Define, inside the function, `is_crowd(window)`: true when `window.level_db >= median + CROWD_ABOVE_MEDIAN_DB`, `window.level_db >= MIN_LEVEL_DB` and `window.flatness >= CROWD_MIN_FLATNESS`. For each run, make
  `Event(kind="crowd", start_seconds=start, end_seconds=end, strength=CROWD_STRENGTH, detail="Sounds like cheering, applause or laughter.")`.
- `quote(text: str) -> str`
  Returns the text unchanged when it has at most `MAX_QUOTE_CHARS` characters; otherwise `text[: MAX_QUOTE_CHARS - 3].rstrip() + "..."` (three full stops, ASCII).
- `speech_events(segments: list[SpeechSegment]) -> list[Event]`
  Leave out every segment whose text has fewer than `SPEECH_MIN_WORDS` words (`len(segment.text.split())`). Go through the rest in order and build stretches: a segment joins the stretch before it when `segment.start_seconds - <the end_seconds of that stretch's last segment> <= SPEECH_JOIN_GAP_SECONDS`, otherwise it starts a new stretch. For each stretch, `text` is its segments' texts joined with one space, and the event is
  `Event(kind="speech", start_seconds=<first segment's start>, end_seconds=<last segment's end>, strength=EXCLAIMED_SPEECH_STRENGTH if "!" in text else SPEECH_STRENGTH, detail=f'Someone says: "{quote(text)}"')`.
- `scene_events(changes: list[SceneChange], duration_seconds: float) -> list[Event]`
  For each change, `end = min(change.at_seconds + SCENE_SECONDS, duration_seconds)`; skip the change when `end <= change.at_seconds` (a cut at the very end). Otherwise
  `Event(kind="scene", start_seconds=change.at_seconds, end_seconds=end, strength=SCENE_STRENGTH, detail="A new scene starts.")`.
- `find_events(windows: list[SoundWindow], changes: list[SceneChange], segments: list[SpeechSegment], duration_seconds: float) -> list[Event]`
  Returns the events of the four functions above together, sorted by `(event.start_seconds, KIND_ORDER.index(event.kind))`.

### Create `backend/tests/test_moment_events.py`
Exactly this content:

```python
import pytest

from app.moments import (
    Event,
    crowd_events,
    find_events,
    loud_events,
    quote,
    scene_events,
    speech_events,
    window_runs,
)
from app.signals import SceneChange, SoundWindow
from app.speech import SpeechSegment

QUIET = -50.0


def sound(seconds: float, louder: dict[float, tuple[float, float]] | None = None) -> list[SoundWindow]:
    """Half-second windows over the given length, all at QUIET with no flatness, except the windows
    whose start is a key of louder, which get its (level_db, flatness)."""
    louder = louder or {}
    windows = []
    for index in range(int(seconds / 0.5)):
        start = index * 0.5
        level, flatness = louder.get(start, (QUIET, 0.0))
        windows.append(SoundWindow(start_seconds=start, level_db=level, flatness=flatness))
    return windows


def span(first: float, last: float, level: float, flatness: float = 0.0) -> dict[float, tuple[float, float]]:
    """The windows from first up to but not including last at this level and flatness."""
    return {first + 0.5 * step: (level, flatness) for step in range(int((last - first) / 0.5))}


def test_runs_join_across_a_gap_of_one_second_and_drop_short_ones() -> None:
    windows = sound(20, {**span(2.0, 3.0, -20), **span(4.0, 5.0, -20), **span(10.0, 10.5, -20)})
    runs = window_runs(windows, lambda window: window.level_db > -30)
    assert [(start, end) for start, end, _ in runs] == [(2.0, 5.0)]
    assert len(runs[0][2]) == 4


def test_a_gap_of_more_than_one_second_starts_a_new_run() -> None:
    windows = sound(20, {**span(2.0, 3.0, -20), **span(4.5, 5.5, -20)})
    runs = window_runs(windows, lambda window: window.level_db > -30)
    assert [(start, end) for start, end, _ in runs] == [(2.0, 3.0), (4.5, 5.5)]


def test_a_loud_part_is_an_event_with_its_strength_and_reason() -> None:
    events = loud_events(sound(30, span(12.0, 16.0, -24.0)))
    assert events == [
        Event(
            kind="loud",
            start_seconds=12.0,
            end_seconds=16.0,
            strength=1.0,
            detail="Loud: 26 dB louder than the rest of the video.",
        )
    ]


def test_loud_strength_grows_with_the_level_above_the_median() -> None:
    events = loud_events(sound(30, span(12.0, 14.0, -36.0)))
    assert len(events) == 1
    assert events[0].strength == pytest.approx(14.0 / 20.0)


def test_less_than_ten_db_above_the_median_is_not_loud() -> None:
    assert loud_events(sound(30, span(12.0, 16.0, -41.0))) == []


def test_a_nearly_silent_video_has_no_loud_events() -> None:
    windows = [SoundWindow(start_seconds=0.5 * i, level_db=-90.0, flatness=0.0) for i in range(60)]
    windows[20:24] = [SoundWindow(start_seconds=0.5 * i, level_db=-60.0, flatness=0.0) for i in range(20, 24)]
    assert loud_events(windows) == []


def test_no_sound_has_no_events() -> None:
    assert loud_events([]) == []
    assert crowd_events([]) == []


def test_noise_like_sound_is_a_crowd() -> None:
    events = crowd_events(sound(30, span(20.0, 24.0, -24.0, flatness=0.15)))
    assert events == [
        Event(
            kind="crowd",
            start_seconds=20.0,
            end_seconds=24.0,
            strength=0.8,
            detail="Sounds like cheering, applause or laughter.",
        )
    ]


def test_a_loud_tone_is_not_a_crowd() -> None:
    assert crowd_events(sound(30, span(12.0, 16.0, -24.0, flatness=0.001))) == []


def test_quiet_noise_is_not_a_crowd() -> None:
    assert crowd_events(sound(30, span(20.0, 24.0, -46.0, flatness=0.3))) == []


def test_speech_of_three_words_or_more_is_an_event() -> None:
    segments = [SpeechSegment(start_seconds=3.0, end_seconds=5.5, text="Happy birthday to you.")]
    assert speech_events(segments) == [
        Event(
            kind="speech",
            start_seconds=3.0,
            end_seconds=5.5,
            strength=0.4,
            detail='Someone says: "Happy birthday to you."',
        )
    ]


def test_close_segments_are_joined_and_an_exclamation_counts_more() -> None:
    segments = [
        SpeechSegment(start_seconds=3.0, end_seconds=4.5, text="Look over there."),
        SpeechSegment(start_seconds=5.5, end_seconds=7.0, text="The dolphins are jumping!"),
        SpeechSegment(start_seconds=12.0, end_seconds=13.0, text="Okay."),
        SpeechSegment(start_seconds=20.0, end_seconds=22.0, text="Time to go home now."),
    ]
    events = speech_events(segments)
    assert [(event.start_seconds, event.end_seconds, event.strength) for event in events] == [
        (3.0, 7.0, 0.6),
        (20.0, 22.0, 0.4),
    ]
    assert events[0].detail == 'Someone says: "Look over there. The dolphins are jumping!"'


def test_a_long_quote_is_cut_to_eighty_characters() -> None:
    text = "word " * 30
    assert quote(text) == ("word " * 16).rstrip()[:77].rstrip() + "..."
    assert len(quote(text)) <= 80
    assert quote("Short and sweet.") == "Short and sweet."


def test_a_scene_change_lasts_four_seconds_but_not_past_the_end() -> None:
    changes = [SceneChange(at_seconds=10.0, score=28.5), SceneChange(at_seconds=28.0, score=20.0)]
    changes.append(SceneChange(at_seconds=30.0, score=15.0))
    events = scene_events(changes, duration_seconds=30.0)
    assert [(event.start_seconds, event.end_seconds) for event in events] == [(10.0, 14.0), (28.0, 30.0)]
    assert {(event.kind, event.strength, event.detail) for event in events} == {("scene", 0.2, "A new scene starts.")}


def test_all_events_come_together_in_order() -> None:
    windows = sound(30, {**span(12.0, 16.0, -24.0), **span(20.0, 24.0, -24.0, flatness=0.15)})
    changes = [SceneChange(at_seconds=10.0, score=28.5), SceneChange(at_seconds=20.0, score=27.4)]
    segments = [SpeechSegment(start_seconds=3.0, end_seconds=5.5, text="Happy birthday to you.")]
    events = find_events(windows, changes, segments, duration_seconds=30.0)
    assert [(event.kind, event.start_seconds) for event in events] == [
        ("speech", 3.0),
        ("scene", 10.0),
        ("loud", 12.0),
        ("loud", 20.0),
        ("crowd", 20.0),
        ("scene", 20.0),
    ]
```

## Constraints
- Python 3.13. Standard library only besides the project's own modules. No new dependencies.
- Do not create or change any file other than the two named above and your report.
- The files this spec gives complete contain a few lines longer than 110 characters. Keep them as given.

## Settings
- runMinutes: 9
- reason: this machine has no dispatcher, so the supervisor starts the coder in the foreground, and its tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order.

- `docker compose build backend`: exit code 0.
- `docker compose run --rm backend pytest -q tests/test_moment_events.py tests/test_documentation.py`: exit code 0, and the last line of the output contains `35 passed`. (Before this task `tests/test_moment_events.py` does not exist.)
