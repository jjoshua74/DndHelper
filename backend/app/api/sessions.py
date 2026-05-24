import json
import logging
import re
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session as DbSession

from app.db import get_db
from app.models import Session, Passage
from app.id_gen import generate_short_id
from app.ingestion.segment import segment_into_passages
from app.ingestion.pipeline import run_ingestion

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


def _parse_date_from_filename(filename: str) -> str:
    """Try to extract YYYY-MM-DD from filename, else return today."""
    match = re.search(r"(\d{4}-\d{2}-\d{2})", filename)
    if match:
        try:
            date.fromisoformat(match.group(1))
            return match.group(1)
        except ValueError:
            pass
    return date.today().isoformat()


@router.post("/upload")
async def upload_session(file: UploadFile = File(...), db: DbSession = Depends(get_db)):
    if not file.filename or not file.filename.endswith(".md"):
        raise HTTPException(400, "Only .md files are accepted")

    content = (await file.read()).decode("utf-8")
    session_date = _parse_date_from_filename(file.filename)
    session_id = generate_short_id("sess")

    session = Session(
        id=session_id,
        date=session_date,
        filename=file.filename,
        raw_markdown=content,
        ingestion_status="pending",
    )
    db.add(session)
    db.flush()

    passages = segment_into_passages(content)
    for idx, passage_text in enumerate(passages):
        db.add(Passage(
            session_id=session_id,
            passage_index=idx,
            text=passage_text,
        ))

    db.commit()

    # Run ingestion pipeline (synchronous)
    ingestion_result = None
    try:
        ingestion_result = run_ingestion(session_id, db)
    except Exception:
        logger.exception(f"Ingestion failed for session {session_id}")

    # Reload status after ingestion
    db.refresh(session)

    return {
        "session_id": session_id,
        "date": session_date,
        "filename": file.filename,
        "passage_count": len(passages),
        "ingestion_status": session.ingestion_status,
        "ingestion": {
            "new_records": ingestion_result.new_records,
            "updated_records": ingestion_result.updated_records,
            "facts_added": ingestion_result.facts_added,
            "relationships_added": ingestion_result.relationships_added,
            "locked_fields_skipped": ingestion_result.locked_fields_skipped,
        } if ingestion_result else None,
    }


@router.get("")
def list_sessions(db: DbSession = Depends(get_db)):
    sessions = db.query(Session).order_by(Session.date.desc()).all()
    return [
        {
            "id": s.id,
            "date": s.date,
            "filename": s.filename,
            "ingestion_status": s.ingestion_status,
            "created_at": s.created_at.isoformat(),
        }
        for s in sessions
    ]


@router.get("/{session_id}")
def get_session(session_id: str, db: DbSession = Depends(get_db)):
    session = db.query(Session).filter(Session.id == session_id).first()
    if not session:
        raise HTTPException(404, "Session not found")
    return {
        "id": session.id,
        "date": session.date,
        "filename": session.filename,
        "raw_markdown": session.raw_markdown,
        "ingestion_status": session.ingestion_status,
        "created_at": session.created_at.isoformat(),
        "passage_count": len(session.passages),
    }
