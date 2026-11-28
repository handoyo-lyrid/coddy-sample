# 045: Group events into ranked candidate moments with reasons

## Goal
The second half of the moment finder in `backend/app/moments.py`: pure functions that group a video's events into candidate moments, give each a span inside the video, a score from 0 to 1 and a plain-language reason, and rank them. The analysis job of a later task stores what `build_candidates` returns. Nothing calls it yet.

## Context
- `backend/app/moments.py` already has the dataclass `Event(kind, start_seconds, end_seconds, strength, detail)`, the tuple `KIND_ORDER = ("loud", "crowd", "speech", "scene")` and the functions that make events. `detail` is already the full sentence an event contributes to a reason, such as `A new scene starts.`. Do not change anything that is in the file now; this task only adds to its end.
- The rules are decided (decision 29 in `.coddy-agent/DECISIONS.md`); this spec gives every number. Do not add, change or leave out a rule.
- Why the score works this way: two different signals at the same moment (a loud sound and a cheering crowd) are better evidence than either alone, but ten scene cuts in a row are no better than one.

## Files

### Change `backend/app/moments.py`
Add, at the end of the file, after the function `find_events`, with two empty lines before it:

1. These constants with their comments, and the dataclass, exactly:

```python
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
```

2. Six functions. Each needs a docstring in the project's style (`.coddy-agent/CODER-GUIDE.md`, "Documentation style") that says what it returns and the rule it applies.

- `group_events(events: list[Event]) -> list[list[Event]]`
  Sort the events by `(event.start_seconds, KIND_ORDER.index(event.kind))`. Go through them keeping `group_end`, the latest `end_seconds` of the current group. An event joins the current group when there is one and `event.start_seconds <= group_end + GROUP_GAP_SECONDS`; then `group_end = max(group_end, event.end_seconds)`. Otherwise the event starts a new group and `group_end = event.end_seconds`. Return the groups in order.
  Example: loud 12 to 16, crowd 16.5 to 18 and scene 20 to 24 give two groups, [loud, crowd] and [scene]. A speech event from 2 to 15 keeps its group open, so a loud event at 15.5 still joins it.
- `place(centre: float, length: float, lower: float, upper: float) -> tuple[float, float]`
  `start = centre - length / 2` and `end = start + length`. If `start < lower`, set `start, end = lower, lower + length`. Then, if `end > upper`, set `start, end = upper - length, upper`. Return `(max(lower, start), end)`. So the span lies inside `lower..upper`, and when it does not fit it is `lower..upper`.
  Examples: `place(10, 3, 0, 30)` is `(8.5, 11.5)`; `place(0.5, 3, 0, 30)` is `(0.0, 3.0)`; `place(29.5, 3, 0, 30)` is `(27.0, 30.0)`; `place(1, 3, 0, 2)` is `(0.0, 2.0)`.
- `score_of(events: list[Event]) -> float`
  Start with `remaining = 1.0`. For each kind in `KIND_ORDER` that has at least one event in the list, multiply `remaining` by `1.0 - <the highest strength among that kind's events>`. Return `round(1.0 - remaining, 3)`.
  Examples: one loud event of 0.5 scores 0.5; loud 0.5 with crowd 0.8 scores 0.9; two scene events of 0.2 score 0.2.
- `reason_of(events: list[Event]) -> str`
  For each kind present, take its strongest event (the first one met when two are equally strong). Order these events by strength, strongest first, and kinds of equal strength in `KIND_ORDER`. Return their `detail` texts joined with one space.
- `candidate_of(group: list[Event], duration_seconds: float) -> Candidate`
  1. `start = max(0.0, <earliest start_seconds in the group> - PAD_SECONDS)` and `end = min(duration_seconds, <latest end_seconds in the group> + PAD_SECONDS)`.
  2. If `end - start < MIN_CANDIDATE_SECONDS`: `start, end = place((start + end) / 2, MIN_CANDIDATE_SECONDS, 0.0, duration_seconds)`.
  3. Else, if `end - start > MAX_CANDIDATE_SECONDS`: take the strongest event of the group (`max(group, key=lambda event: event.strength)`, which gives the first of equally strong ones), its middle `(start_seconds + end_seconds) / 2`, and `start, end = place(middle, MAX_CANDIDATE_SECONDS, start, end)`, so the cut span stays inside the padded one.
  4. Return `Candidate(start_seconds=round(start, 2), end_seconds=round(end, 2), score=score_of(group), reason=reason_of(group), events=tuple(group))`.
  Examples (video of 30 seconds unless said): loud 12 to 16 gives 11 to 17. Loud 10 to 10.5 is padded to 9 to 11.5, which is widened around 10.25 to 8.75 to 11.75. Loud 0 to 0.5 gives 0 to 3. Scene 28 to 30 gives 27 to 30. In a video of 120 seconds, speech 5 to 50 with loud 40 to 44 is padded to 4 to 51, and 30 seconds around 42 would end at 57, so it becomes 21 to 51.
- `build_candidates(events: list[Event], duration_seconds: float) -> list[Candidate]`
  Return `[]` when `duration_seconds <= 0`. Otherwise make one candidate per group from `group_events(events)`, sort them by `(-candidate.score, candidate.start_seconds)`, and return the first `MAX_CANDIDATES`.

### Create `backend/tests/test_moment_candidates.py`
Exactly this content:

```python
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
```

## Constraints
- Python 3.13. No new dependencies.
- Do not create or change any file other than the two named above and your report. Do not change what `backend/app/moments.py` already contains.
- The files this spec gives complete contain a few lines longer than 110 characters. Keep them as given.

## Settings
- runMinutes: 9
- reason: this machine has no dispatcher, so the supervisor starts the coder in the foreground, and its tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order.

- `docker compose build backend`: exit code 0.
- `docker compose run --rm backend pytest -q tests/test_moment_candidates.py tests/test_moment_events.py tests/test_documentation.py`: exit code 0, and the last line of the output contains `52 passed`. (Before this task `tests/test_moment_candidates.py` does not exist.)
