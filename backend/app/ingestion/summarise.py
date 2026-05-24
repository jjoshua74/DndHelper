"""Compute record_summary from stored facts + overrides."""

import json
import logging

from sqlalchemy.orm import Session as DbSession

from app.models import Record, Fact, Override, RecordSummary, Session

logger = logging.getLogger(__name__)

# Fields to include in key_fields_json per record type
_KEY_FIELDS = {
    "player_character": ["race", "classes", "status"],
    "party_member": ["race", "classes", "status"],
    "npc": ["race", "alignment_to_party", "location", "title", "status"],
    "faction": ["alignment_to_party", "location", "goal", "domain"],
    "place": ["location", "status", "notable_trait"],
    "world_lore": ["domain", "status"],
}


def compute_summary_for_record(record: Record, session_date: str, db: DbSession):
    """Recompute the materialized summary for a single record."""
    # Get all facts for this record
    facts = db.query(Fact).filter(Fact.record_id == record.id).all()
    overrides = db.query(Override).filter(Override.record_id == record.id).all()
    override_map = {o.field_name: o.value for o in overrides}

    # Build effective field values: override wins over latest fact
    field_values: dict[str, str] = {}
    for fact in facts:
        # Facts are additive; latest fact for a field wins
        field_values[fact.field_name] = fact.value
    # Overrides always win
    field_values.update(override_map)

    # Build key_fields from type-appropriate field list
    type_fields = _KEY_FIELDS.get(record.type, [])
    key_fields = {k: v for k, v in field_values.items() if k in type_fields and v}

    # Build summary_1l: a short sentence from key_fields
    summary = _build_summary(record.canonical_name, record.type, key_fields)

    # Upsert record_summary
    existing = db.query(RecordSummary).filter(RecordSummary.record_id == record.id).first()
    if existing:
        existing.summary_1l = summary[:160]
        existing.key_fields_json = json.dumps(key_fields)
        existing.updated_session_date = session_date
    else:
        db.add(RecordSummary(
            record_id=record.id,
            summary_1l=summary[:160],
            key_fields_json=json.dumps(key_fields),
            updated_session_date=session_date,
        ))


def _build_summary(name: str, record_type: str, key_fields: dict[str, str]) -> str:
    """Generate a <=160 char summary from key fields."""
    parts = [name]

    if record_type in ("npc", "party_member", "player_character"):
        if "race" in key_fields:
            parts.append(key_fields["race"])
        if "classes" in key_fields:
            parts.append(key_fields["classes"])
        if "title" in key_fields:
            parts.append(key_fields["title"])
        if "alignment_to_party" in key_fields:
            parts.append(f"({key_fields['alignment_to_party']})")
    elif record_type == "faction":
        if "goal" in key_fields:
            parts.append(f"— {key_fields['goal']}")
        if "alignment_to_party" in key_fields:
            parts.append(f"({key_fields['alignment_to_party']})")
    elif record_type == "place":
        if "notable_trait" in key_fields:
            parts.append(f"— {key_fields['notable_trait']}")
    elif record_type == "world_lore":
        if "domain" in key_fields:
            parts.append(f"({key_fields['domain']})")

    if "location" in key_fields:
        parts.append(f"in {key_fields['location']}")
    if "status" in key_fields and key_fields["status"].lower() not in ("alive", "active", "unknown"):
        parts.append(f"[{key_fields['status']}]")

    summary = " ".join(parts)
    return summary[:160]


def recompute_all_summaries(session_date: str, db: DbSession):
    """Recompute summaries for all records. Call after ingestion."""
    records = db.query(Record).all()
    for record in records:
        compute_summary_for_record(record, session_date, db)
