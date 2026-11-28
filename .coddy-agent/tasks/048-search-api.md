# 048: Search the transcripts

## Goal
A person can search what was said in their videos. A new router module `backend/app/search.py` has one route, `GET /api/search?q=...`, which looks in the transcripts that the analysis stored and returns the matching pieces of speech, best match first, with the video and the time of each.

## Context
- The transcripts are rows of the model `TranscriptSegment` in `backend/app/models.py`: `video_id`, `start_seconds`, `end_seconds`, `content` (the words), and `search_vector`, a column Postgres computes itself as `to_tsvector('simple', content)`, with a GIN index. The `simple` configuration splits words and ignores case but does no stemming, so it works the same for every language. The code only reads `search_vector`, never writes it.
- `websearch_to_tsquery('simple', <text>)` turns what a person types into a query the way web search engines do: all words must appear, `"quoted words"` must appear in that order, `or` allows either side, a leading `-` excludes a word. `search_vector @@ <query>` is true for a matching row and `ts_rank(search_vector, <query>)` says how well it matches. Use these through SQLAlchemy's `func` and `.op("@@")`.
- The API shape is decided (decision 32 in `.coddy-agent/DECISIONS.md`). Follow the pattern of `backend/app/clips.py` for a router module.

## Files

### Change `backend/app/schemas.py`
Add at the end of the file, after `moment_to_out`, with two empty lines before it, exactly:

```python
class SearchHit(BaseModel):
    """One piece of speech that matches a search: the video it is in and that video's file name, where
    it is said in seconds, and the words."""

    video_id: uuid.UUID
    filename: str
    start_seconds: float
    end_seconds: float
    text: str


class SearchResults(BaseModel):
    """The answer to `GET /api/search`: the best matches, and how many pieces of speech match in all."""

    items: list[SearchHit]
    total: int
```

### Create `backend/app/search.py`
1. The module docstring, exactly:

```python
"""The route that searches what was said in the videos: `GET /api/search`.

The transcripts are in the table `transcript_segments`, whose `search_vector` column Postgres computes
with the `simple` configuration (no stemming, so it works the same in every language).
"""
```

2. Imports: `APIRouter`, `Depends`, `HTTPException`, `Query` from `fastapi`; `func` and `select` from `sqlalchemy`; `Session` from `sqlalchemy.orm`; `get_session` from `app.db`; `TranscriptSegment` and `Video` from `app.models`; `SearchHit` and `SearchResults` from `app.schemas`.

3. `router = APIRouter(prefix="/api")`.

4. One route:

```python
@router.get("/search")
def search_transcripts(
    q: str = Query(min_length=1, max_length=200),
    limit: int = Query(default=20, ge=1, le=100),
    session: Session = Depends(get_session),
) -> SearchResults:
```

with a docstring that says what it returns (the pieces of speech that match, best first, and how many match in all), how a query is read (the four rules in "Context", and that case does not matter), how equal matches are ordered (newest video first, then in the order they are said), and `Raises HTTPException 422 when the query is empty once trimmed.`

Steps:
  1. `text = q.strip()`; when it is empty, raise `HTTPException(status_code=422, detail="query is empty")`.
  2. `query = func.websearch_to_tsquery("simple", text)` and `matches = TranscriptSegment.search_vector.op("@@")(query)`.
  3. `total` is the number of transcript segments that match: `session.scalar(select(func.count()).select_from(TranscriptSegment).where(matches))`.
  4. Select `TranscriptSegment` and `Video.filename`, joined on `Video.id == TranscriptSegment.video_id`, where `matches`, ordered by `func.ts_rank(TranscriptSegment.search_vector, query).desc()`, then `Video.created_at.desc()`, then `TranscriptSegment.start_seconds`, at most `limit` rows.
  5. Return `SearchResults(items=[...], total=total)`, one `SearchHit(video_id=segment.video_id, filename=filename, start_seconds=segment.start_seconds, end_seconds=segment.end_seconds, text=segment.content)` per row, in that order.

### Change `backend/app/main.py`
Add the import `from app.search import router as search_router` after the line that imports `moment_router`, and `app.include_router(search_router)` after `app.include_router(moment_router)`. Nothing else changes.

### Create `backend/tests/test_search_api.py`
Exactly this content:

```python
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
```

## Constraints
- Python 3.13. No new dependencies. No change to the database.
- Do not create or change any file other than the four named above and your report.
- The test file contains a few lines longer than 110 characters. Keep them as given.

## Settings
- runMinutes: 9
- reason: this machine has no dispatcher, so the supervisor starts the coder in the foreground, and its tool can hold a foreground command for at most 10 minutes

## Acceptance
Run these in the repository root, in this order.

- `docker compose build backend`: exit code 0.
- `docker compose run --rm backend pytest -q tests/test_search_api.py tests/test_documentation.py`: exit code 0, and the last line of the output contains `36 passed`. (Before this task `tests/test_search_api.py` does not exist.)
