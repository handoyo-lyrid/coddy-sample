import pytest

from app.moments import Candidate, Event, build_candidates, candidate_of, group_events, place, reason_of, score_of

LOUD = "Loud: 26 dB louder than the rest of the video."
CROWD = "Sounds like cheering, applause or laughter."
SCENE = "A new scene starts."


def event(kind: str, start: float, end: float, strength: float, detail: str = "") -> Event:
    """An event of this kind and span; the detail defaults to one that names the kind."""
    return Event(kind=kind, start_seconds=start, end_seconds=end, strength=strength, detail=detail or f"{kind}.")


def test_events_close_together_form_one_group() -> None:
    loud = event("loud", 12.0, 16.0, 1.0)
    crowd = event("crowd", 16.5, 18.0, 0.8)
    later = event("scene", 20.0, 24.0, 0.2)
    assert group_events([later, crowd, loud]) == [[loud, crowd], [later]]


def test_a_long_event_keeps_its_group_open() -> None:
    speech = event("speech", 2.0, 15.0, 0.4)
    scene = event("scene", 10.0, 14.0, 0.2)
    loud = event("loud", 15.5, 17.0, 0.5)
    assert group_events([speech, scene, loud]) == [[speech, scene, loud]]


@pytest.mark.parametrize(
    ("centre", "length", "lower", "upper", "expected"),
    [
        (10.0, 3.0, 0.0, 30.0, (8.5, 11.5)),
        (0.5, 3.0, 0.0, 30.0, (0.0, 3.0)),
        (29.5, 3.0, 0.0, 30.0, (27.0, 30.0)),
        (1.0, 3.0, 0.0, 2.0, (0.0, 2.0)),
    ],
)
def test_a_span_is_placed_inside_its_limits(
    centre: float, length: float, lower: float, upper: float, expected: tuple[float, float]
) -> None:
    assert place(centre, length, lower, upper) == expected


def test_different_kinds_add_up_and_one_kind_counts_once() -> None:
    assert score_of([event("loud", 0, 1, 0.5)]) == 0.5
    assert score_of([event("loud", 0, 1, 0.5), event("crowd", 0, 1, 0.8)]) == 0.9
    assert score_of([event("scene", 0, 1, 0.2), event("scene", 5, 6, 0.2)]) == 0.2


def test_the_reason_starts_with_the_strongest_kind() -> None:
    events = [event("scene", 10, 14, 0.2, SCENE), event("crowd", 12, 16, 0.8, CROWD), event("loud", 12, 16, 1.0, LOUD)]
    assert reason_of(events) == f"{LOUD} {CROWD} {SCENE}"


def test_kinds_of_equal_strength_keep_their_order() -> None:
    events = [event("speech", 3, 5, 0.8, "Speech."), event("crowd", 4, 6, 0.8, CROWD)]
    assert reason_of(events) == f"{CROWD} Speech."


def test_a_candidate_is_padded_by_a_second_on_each_side() -> None:
    loud = event("loud", 12.0, 16.0, 1.0, LOUD)
    assert candidate_of([loud], 30.0) == Candidate(
        start_seconds=11.0, end_seconds=17.0, score=1.0, reason=LOUD, events=(loud,)
    )


def test_a_short_candidate_is_widened_to_three_seconds() -> None:
    candidate = candidate_of([event("loud", 10.0, 10.5, 0.6)], 30.0)
    assert (candidate.start_seconds, candidate.end_seconds) == (8.75, 11.75)


def test_a_candidate_at_the_start_stays_inside_the_video() -> None:
    candidate = candidate_of([event("loud", 0.0, 0.5, 0.6)], 30.0)
    assert (candidate.start_seconds, candidate.end_seconds) == (0.0, 3.0)


def test_a_candidate_never_goes_past_the_end() -> None:
    candidate = candidate_of([event("scene", 28.0, 30.0, 0.2)], 30.0)
    assert (candidate.start_seconds, candidate.end_seconds) == (27.0, 30.0)


def test_a_long_candidate_is_cut_to_thirty_seconds_around_its_strongest_event() -> None:
    group = [event("speech", 5.0, 50.0, 0.4), event("loud", 40.0, 44.0, 1.0)]
    candidate = candidate_of(group, 120.0)
    # Padded, the group runs from 4 to 51. Thirty seconds around the loud part's middle (42) would end
    # at 57, past the padded end, so the span is moved back to end at 51.
    assert (candidate.start_seconds, candidate.end_seconds) == (21.0, 51.0)


def test_candidates_are_ranked_by_score_then_by_start() -> None:
    events = [
        event("scene", 1.0, 5.0, 0.2, SCENE),
        event("loud", 12.0, 16.0, 1.0, LOUD),
        event("scene", 20.0, 24.0, 0.2, SCENE),
        event("crowd", 30.0, 34.0, 0.8, CROWD),
    ]
    candidates = build_candidates(events, 60.0)
    assert [(candidate.start_seconds, candidate.score) for candidate in candidates] == [
        (11.0, 1.0),
        (29.0, 0.8),
        (0.0, 0.2),
        (19.0, 0.2),
    ]


def test_at_most_twelve_candidates_are_kept() -> None:
    events = [event("scene", 10.0 * i, 10.0 * i + 4.0, 0.2 + i / 100) for i in range(15)]
    candidates = build_candidates(events, 200.0)
    assert len(candidates) == 12
    assert [candidate.score for candidate in candidates] == sorted((candidate.score for candidate in candidates), reverse=True)
    assert candidates[0].start_seconds == 139.0


def test_no_events_or_no_length_give_no_candidates() -> None:
    assert build_candidates([], 30.0) == []
    assert build_candidates([event("loud", 1.0, 2.0, 1.0)], 0.0) == []
