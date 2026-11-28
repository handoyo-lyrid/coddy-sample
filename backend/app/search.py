"""The route that searches what was said in the videos: `GET /api/search`.

The transcripts are in the table `transcript_segments`, whose `search_vector` column Postgres computes
with the `simple` configuration (no stemming, so it works the same in every language).
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import TranscriptSegment, Video
from app.schemas import SearchHit, SearchResults

router = APIRouter(prefix="/api")


@router.get("/search")
def search_transcripts(
    q: str = Query(min_length=1, max_length=200),
    limit: int = Query(default=20, ge=1, le=100),
    session: Session = Depends(get_session),
) -> SearchResults:
    """Return the pieces of speech that match the query, best first, and how many match in all.

    The query is read the way a search engine reads it (`websearch_to_tsquery` with the `simple`
    configuration): all words must appear, "quoted words" must appear in that order, `or` allows
    either side, and a leading `-` excludes a word; case does not matter. Equal matches are ordered
    newest video first, then in the order they are said.

    Raises HTTPException 422 when the query is empty once trimmed.
    """
    text = q.strip()
    if not text:
        raise HTTPException(status_code=422, detail="query is empty")
    query = func.websearch_to_tsquery("simple", text)
    matches = TranscriptSegment.search_vector.op("@@")(query)
    total = session.scalar(select(func.count()).select_from(TranscriptSegment).where(matches))
    statement = (
        select(TranscriptSegment, Video.filename)
        .join(Video, Video.id == TranscriptSegment.video_id)
        .where(matches)
        .order_by(
            func.ts_rank(TranscriptSegment.search_vector, query).desc(),
            Video.created_at.desc(),
            TranscriptSegment.start_seconds,
        )
        .limit(limit)
    )
    rows = session.execute(statement).all()
    items = [
        SearchHit(
            video_id=segment.video_id,
            filename=filename,
            start_seconds=segment.start_seconds,
            end_seconds=segment.end_seconds,
            text=segment.content,
        )
        for segment, filename in rows
    ]
    return SearchResults(items=items, total=total)
