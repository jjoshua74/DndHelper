from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.orm import Session as DbSession

from app.db import get_db

router = APIRouter(prefix="/api/search", tags=["search"])


@router.get("")
def search_fts(
    q: str = Query(..., min_length=1),
    scope: Optional[str] = Query("records", pattern="^(records|sessions|all)$"),
    limit: int = Query(20, ge=1, le=100),
    db: DbSession = Depends(get_db),
):
    """Full-text search across records and/or sessions."""
    results = {"records": [], "sessions": []}
    fts_query = q

    if scope in ("records", "all"):
        rows = db.execute(
            text(
                "SELECT rowid, canonical_name, aliases, summary_1l "
                "FROM record_fts WHERE record_fts MATCH :q "
                "ORDER BY rank LIMIT :limit"
            ),
            {"q": fts_query, "limit": limit},
        ).fetchall()
        results["records"] = [
            {"rowid": r[0], "name": r[1], "aliases": r[2], "summary": r[3]}
            for r in rows
        ]

    if scope in ("sessions", "all"):
        rows = db.execute(
            text(
                "SELECT rowid, snippet(session_fts, 0, '<mark>', '</mark>', '...', 40) "
                "FROM session_fts WHERE session_fts MATCH :q "
                "ORDER BY rank LIMIT :limit"
            ),
            {"q": fts_query, "limit": limit},
        ).fetchall()
        results["sessions"] = [
            {"rowid": r[0], "snippet": r[1]}
            for r in rows
        ]

    return results
