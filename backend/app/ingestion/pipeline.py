"""Ingestion pipeline orchestrator: segments → extract → dedupe → store → summarise → FTS."""

import logging
from dataclasses import dataclass

from sqlalchemy.orm import Session as DbSession

from app.models import Session, Passage, Fact, Override, Relationship
from app.db import rebuild_session_fts, rebuild_record_fts
from app.ingestion.extract import extract_all
from app.ingestion.dedupe import resolve_all_entities
from app.ingestion.summarise import recompute_all_summaries
from app.settings import settings

logger = logging.getLogger(__name__)


@dataclass
class IngestionResult:
    new_records: int = 0
    updated_records: int = 0
    facts_added: int = 0
    relationships_added: int = 0
    locked_fields_skipped: int = 0


def run_ingestion(session_id: str, db: DbSession) -> IngestionResult:
    """Run the full ingestion pipeline for a session. Synchronous."""
    result = IngestionResult()

    session = db.query(Session).filter(Session.id == session_id).first()
    if not session:
        raise ValueError(f"Session {session_id} not found")

    # Skip if no API key
    if not settings.anthropic_api_key:
        logger.warning("No ANTHROPIC_API_KEY set — skipping ingestion")
        return result

    session.ingestion_status = "processing"
    db.flush()

    try:
        # Load passages
        passages = (
            db.query(Passage)
            .filter(Passage.session_id == session_id)
            .order_by(Passage.passage_index)
            .all()
        )
        passage_texts = [p.text for p in passages]
        passage_id_map = {i: p.id for i, p in enumerate(passages)}

        if not passage_texts:
            session.ingestion_status = "complete"
            db.commit()
            return result

        # Run extraction (Pass A + Pass B)
        extraction = extract_all(passage_texts)

        # Resolve entities → records (dedupe)
        existing_record_ids = {r.id for r in db.query(Session).all()}  # for counting new vs updated
        name_to_record = resolve_all_entities(extraction.entities, db)
        db.flush()

        # Count new vs updated
        seen_record_ids: set[str] = set()
        pre_existing_ids = {r.id for r in db.query(Fact).with_entities(Fact.record_id).distinct().all()}
        for record in name_to_record.values():
            if record.id not in seen_record_ids:
                seen_record_ids.add(record.id)
                if record.id in pre_existing_ids:
                    result.updated_records += 1
                else:
                    result.new_records += 1

        # Store facts
        locked_fields = _get_locked_fields(db)
        for fact in extraction.facts:
            record = name_to_record.get(fact.entity_name.lower())
            if not record:
                continue

            # Check if field is locked
            lock_key = (record.id, fact.field_name)
            if lock_key in locked_fields:
                result.locked_fields_skipped += 1
                continue

            # Find the passage_id — the fact was extracted from batch, so we
            # map back approximately (facts don't carry passage index from Claude,
            # so store session-level)
            db.add(Fact(
                record_id=record.id,
                field_name=fact.field_name,
                value=fact.value,
                session_id=session_id,
                passage_id=None,  # Could be refined with passage-level batching
                quote_snippet=fact.quote_snippet[:200],
            ))
            result.facts_added += 1

        # Store relationships
        for rel in extraction.relationships:
            from_record = name_to_record.get(rel.from_entity.lower())
            to_record = name_to_record.get(rel.to_entity.lower())
            if not from_record or not to_record:
                continue

            db.add(Relationship(
                from_record_id=from_record.id,
                relation_type=rel.relation_type,
                to_record_id=to_record.id,
                session_id=session_id,
                passage_id=None,
                quote_snippet=rel.quote_snippet[:200],
            ))
            result.relationships_added += 1

        db.flush()

        # Recompute summaries for all affected records
        recompute_all_summaries(session.date, db)

        # Rebuild FTS indexes
        conn = db.get_bind().connect()
        rebuild_session_fts(conn)
        rebuild_record_fts(conn)
        conn.close()

        session.ingestion_status = "complete"
        db.commit()

        logger.info(
            f"Ingestion complete for {session_id}: "
            f"{result.new_records} new, {result.updated_records} updated, "
            f"{result.facts_added} facts, {result.relationships_added} relationships"
        )

    except Exception:
        logger.exception(f"Ingestion failed for session {session_id}")
        db.rollback()
        session.ingestion_status = "failed"
        db.commit()
        raise

    return result


def _get_locked_fields(db: DbSession) -> set[tuple[str, str]]:
    """Return set of (record_id, field_name) for locked overrides."""
    locked = (
        db.query(Override.record_id, Override.field_name)
        .filter(Override.is_locked == True)
        .all()
    )
    return {(r, f) for r, f in locked}
