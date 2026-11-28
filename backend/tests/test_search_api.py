import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.db import get_session_factory
from app.main import app
from app.models import TranscriptSegment, Video

pytestmark = pytest.mark.usefixtures("clean_library")

client = TestClient(app)

BASE = datetime(2026, 7, 1, 12, 0, 0, tzinfo=timezone.utc)


def add_video(filename: str, minutes: int, said: list[tuple[float, float, str]]) -> str:
    """Store a ready video created `minutes` after BASE with these pieces of speech, and return its id."""
    video_id = uuid.uuid4()
    with get_session_factory()() as session:
        session.add(
            Video(
                id=video_id,
                filename=filename,
                size_bytes=1000,
                original_key=f"originals/{video_id}/original.mov",
                part_size=16 * 1024 * 1024,
                status="ready",
                duration_seconds=60.0,
                analysis_status="done",
                created_at=BASE + timedelta(minutes=minutes),
            )
        )
        session.flush()
        for start, end, content in said:
            session.add(TranscriptSegment(video_id=video_id, start_seconds=start, end_seconds=end, content=content))
        session.commit()
    return str(video_id)


def search(query: str, **params: object) -> dict:
    """Ask the search API and return the answer's body, checking that it answered 200."""
    response = client.get("/api/search", params={"q": query, **params})
    assert response.status_code == 200
    return response.json()


def texts(body: dict) -> list[str]:
    """The words of each hit, in the order the API gave them."""
    return [item["text"] for item in body["items"]]


@pytest.fixture
def library() -> dict[str, str]:
    """Two videos with a few things said in each; returns their ids by name."""
    beach = add_video(
        "beach.mov",
        1,
        [(3.0, 5.5, "Look at the dolphins!"), (12.0, 14.0, "The water is cold."), (20.0, 23.0, "Happy birthday Anna")],
    )
    party = add_video("party.mov", 2, [(1.0, 2.5, "Happy birthday to you"), (8.0, 9.0, "Dolphins on the cake")])
    return {"beach": beach, "party": party}


def test_a_word_finds_where_it_is_said(library: dict[str, str]) -> None:
    body = search("water")
    assert body == {
        "items": [
            {
                "video_id": library["beach"],
                "filename": "beach.mov",
                "start_seconds": 12.0,
                "end_seconds": 14.0,
                "text": "The water is cold.",
            }
        ],
        "total": 1,
    }


def test_case_does_not_matter(library: dict[str, str]) -> None:
    assert sorted(texts(search("DOLPHINS"))) == ["Dolphins on the cake", "Look at the dolphins!"]


def test_all_words_must_appear(library: dict[str, str]) -> None:
    assert texts(search("birthday anna")) == ["Happy birthday Anna"]


def test_quoted_words_must_appear_in_order(library: dict[str, str]) -> None:
    assert texts(search('"birthday to"')) == ["Happy birthday to you"]


def test_or_allows_either_word_and_a_minus_excludes_one(library: dict[str, str]) -> None:
    assert sorted(texts(search("cold or cake"))) == ["Dolphins on the cake", "The water is cold."]
    assert texts(search("dolphins -cake")) == ["Look at the dolphins!"]


def test_equal_matches_come_newest_video_first(library: dict[str, str]) -> None:
    body = search("happy birthday")
    assert [item["filename"] for item in body["items"]] == ["party.mov", "beach.mov"]
    assert body["total"] == 2


def test_the_limit_cuts_the_list_but_not_the_total(library: dict[str, str]) -> None:
    body = search("happy", limit=1)
    assert (len(body["items"]), body["total"]) == (1, 2)


def test_a_word_nobody_said_finds_nothing(library: dict[str, str]) -> None:
    assert search("penguins") == {"items": [], "total": 0}


def test_an_empty_query_is_refused() -> None:
    response = client.get("/api/search", params={"q": "   "})
    assert (response.status_code, response.json()) == (422, {"detail": "query is empty"})


@pytest.mark.parametrize("params", [{}, {"q": ""}, {"q": "x" * 201}, {"q": "a", "limit": 0}, {"q": "a", "limit": 101}])
def test_bad_parameters_are_refused(params: dict[str, object]) -> None:
    assert client.get("/api/search", params=params).status_code == 422
