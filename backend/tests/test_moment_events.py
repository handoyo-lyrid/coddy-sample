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
