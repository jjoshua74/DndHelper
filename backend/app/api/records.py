import json
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import or_
from sqlalchemy.orm import Session as DbSession

from app.db import get_db
from app.models import Record, Fact, Override, Relationship, RecordSummary, RECORD_TYPES
from app.id_gen import generate_short_id

router = APIRouter(prefix="/api/records", tags=["records"])


class RecordCreate(BaseModel):
    type: str
    canonical_name: str
    aliases: list[str] = []


class OverrideUpdate(BaseModel):
    field_name: str
    value: str
    is_locked: bool = False


def _record_to_card(record: Record) -> dict:
    summary = record.summary
    return {
        "id": record.id,
        "type": record.type,
        "name": record.canonical_name,
        "aliases": json.loads(record.aliases_json),
        "possible_duplicate": record.possible_duplicate,
        "summary_1l": summary.summary_1l if summary else "",
        "key_fields": json.loads(summary.key_fields_json) if summary else {},
        "updated_session_date": summary.updated_session_date if summary else None,
    }


def _record_detail(record: Record, db: DbSession) -> dict:
    card = _record_to_card(record)

    facts = db.query(Fact).filter(Fact.record_id == record.id).all()
    overrides = db.query(Override).filter(Override.record_id == record.id).all()
    override_map = {o.field_name: {"value": o.value, "is_locked": o.is_locked} for o in overrides}

    rels_from = db.query(Relationship).filter(Relationship.from_record_id == record.id).all()
    rels_to = db.query(Relationship).filter(Relationship.to_record_id == record.id).all()

    return {
        **card,
        "facts": [
            {
                "id": f.id,
                "field_name": f.field_name,
                "value": f.value,
                "session_id": f.session_id,
                "passage_id": f.passage_id,
                "quote_snippet": f.quote_snippet,
            }
            for f in facts
        ],
        "overrides": override_map,
        "relationships": [
            {
                "id": r.id,
                "direction": "from",
                "relation_type": r.relation_type,
                "related_record_id": r.to_record_id,
                "session_id": r.session_id,
                "quote_snippet": r.quote_snippet,
            }
            for r in rels_from
        ] + [
            {
                "id": r.id,
                "direction": "to",
                "relation_type": r.relation_type,
                "related_record_id": r.from_record_id,
                "session_id": r.session_id,
                "quote_snippet": r.quote_snippet,
            }
            for r in rels_to
        ],
    }


@router.get("")
def list_records(
    type: Optional[str] = Query(None),
    query: Optional[str] = Query(None),
    db: DbSession = Depends(get_db),
):
    q = db.query(Record)
    if type:
        if type not in RECORD_TYPES:
            raise HTTPException(400, f"Invalid type. Must be one of: {RECORD_TYPES}")
        q = q.filter(Record.type == type)
    if query:
        pattern = f"%{query}%"
        q = q.filter(or_(
            Record.canonical_name.ilike(pattern),
            Record.aliases_json.ilike(pattern),
        ))
    records = q.order_by(Record.canonical_name).all()
    return [_record_to_card(r) for r in records]


@router.post("")
def create_record(body: RecordCreate, db: DbSession = Depends(get_db)):
    if body.type not in RECORD_TYPES:
        raise HTTPException(400, f"Invalid type. Must be one of: {RECORD_TYPES}")

    record_id = generate_short_id(body.type)
    record = Record(
        id=record_id,
        type=body.type,
        canonical_name=body.canonical_name,
        aliases_json=json.dumps(body.aliases),
    )
    db.add(record)
    db.add(RecordSummary(record_id=record_id))
    db.commit()
    return _record_to_card(record)


@router.get("/{record_id}")
def get_record(record_id: str, db: DbSession = Depends(get_db)):
    record = db.query(Record).filter(Record.id == record_id).first()
    if not record:
        raise HTTPException(404, "Record not found")
    return _record_detail(record, db)


@router.patch("/{record_id}/overrides")
def update_override(record_id: str, body: OverrideUpdate, db: DbSession = Depends(get_db)):
    record = db.query(Record).filter(Record.id == record_id).first()
    if not record:
        raise HTTPException(404, "Record not found")

    existing = db.query(Override).filter(
        Override.record_id == record_id,
        Override.field_name == body.field_name,
    ).first()

    if existing:
        existing.value = body.value
        existing.is_locked = body.is_locked
        existing.updated_at = datetime.utcnow()
    else:
        db.add(Override(
            record_id=record_id,
            field_name=body.field_name,
            value=body.value,
            is_locked=body.is_locked,
        ))

    db.commit()
    return {"status": "ok"}
