"""Deduplication: match extracted entities to existing records or create new ones."""

import json
import logging

from sqlalchemy.orm import Session as DbSession

from app.models import Record, RecordSummary
from app.id_gen import generate_short_id
from app.ingestion.extract import EntityCandidate

logger = logging.getLogger(__name__)


def resolve_entity(entity: EntityCandidate, db: DbSession) -> Record:
    """Find existing record matching entity, or create a new one.

    Match rules:
    1. Exact canonical_name match (case-insensitive) within same type.
    2. Alias match: entity name or aliases match any existing record's name or aliases.
    3. No match → create new record.
    """
    entity_names = {entity.name.lower()} | {a.lower() for a in entity.aliases}

    # Query all records of the same type
    candidates = db.query(Record).filter(Record.type == entity.type).all()

    for record in candidates:
        record_names = {record.canonical_name.lower()}
        try:
            aliases = json.loads(record.aliases_json)
            record_names |= {a.lower() for a in aliases}
        except (json.JSONDecodeError, TypeError):
            pass

        # Check overlap
        if entity_names & record_names:
            # Merge any new aliases into existing record
            existing_aliases = json.loads(record.aliases_json) if record.aliases_json else []
            existing_lower = {a.lower() for a in existing_aliases} | {record.canonical_name.lower()}
            for alias in entity.aliases + [entity.name]:
                if alias.lower() not in existing_lower:
                    existing_aliases.append(alias)
                    existing_lower.add(alias.lower())
            record.aliases_json = json.dumps(existing_aliases)
            return record

    # No match — create new record
    record_id = generate_short_id(entity.type)
    record = Record(
        id=record_id,
        type=entity.type,
        canonical_name=entity.name,
        aliases_json=json.dumps(entity.aliases),
        possible_duplicate=False,
    )
    db.add(record)
    db.add(RecordSummary(record_id=record_id))
    db.flush()

    logger.info(f"Created new record: {record_id} ({entity.type}) {entity.name}")
    return record


def resolve_all_entities(
    entities: list[EntityCandidate], db: DbSession
) -> dict[str, Record]:
    """Resolve all entities, returning a name→Record mapping.

    Keys include canonical name + all aliases (lowercased).
    """
    name_to_record: dict[str, Record] = {}

    for entity in entities:
        record = resolve_entity(entity, db)

        # Map all names (canonical + aliases) to the record
        name_to_record[entity.name.lower()] = record
        for alias in entity.aliases:
            name_to_record[alias.lower()] = record

    return name_to_record
