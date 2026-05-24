"""Pass A (entity spotting) and Pass B (facts/relationships) using Claude."""

import json
import logging
from dataclasses import dataclass, field

import anthropic

from app.settings import settings

logger = logging.getLogger(__name__)

_MODEL = "claude-sonnet-4-20250514"

# ---------- Data classes for extraction results ----------


@dataclass
class EntityCandidate:
    type: str
    name: str
    aliases: list[str] = field(default_factory=list)


@dataclass
class ExtractedFact:
    entity_name: str
    entity_type: str
    field_name: str
    value: str
    quote_snippet: str


@dataclass
class ExtractedRelationship:
    from_entity: str
    from_type: str
    relation_type: str
    to_entity: str
    to_type: str
    quote_snippet: str


@dataclass
class ExtractionResult:
    entities: list[EntityCandidate]
    facts: list[ExtractedFact]
    relationships: list[ExtractedRelationship]


# ---------- Tool schemas for structured output ----------

_ENTITY_TOOL = {
    "name": "report_entities",
    "description": "Report all entities found in the D&D session passage(s).",
    "input_schema": {
        "type": "object",
        "properties": {
            "entities": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "type": {
                            "type": "string",
                            "enum": [
                                "player_character",
                                "party_member",
                                "npc",
                                "faction",
                                "place",
                                "world_lore",
                            ],
                        },
                        "name": {"type": "string"},
                        "aliases": {
                            "type": "array",
                            "items": {"type": "string"},
                        },
                    },
                    "required": ["type", "name"],
                },
            },
        },
        "required": ["entities"],
    },
}

_FACTS_TOOL = {
    "name": "report_facts_and_relationships",
    "description": "Report facts and relationships extracted from D&D session passage(s).",
    "input_schema": {
        "type": "object",
        "properties": {
            "facts": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "entity_name": {"type": "string"},
                        "entity_type": {
                            "type": "string",
                            "enum": [
                                "player_character",
                                "party_member",
                                "npc",
                                "faction",
                                "place",
                                "world_lore",
                            ],
                        },
                        "field_name": {
                            "type": "string",
                            "description": "One of: race, classes, location, alignment_to_party, status, general_description, entry, title, domain, goal, membership, notable_trait",
                        },
                        "value": {"type": "string"},
                        "quote_snippet": {
                            "type": "string",
                            "description": "Exact quote from the text (max 200 chars) supporting this fact.",
                        },
                    },
                    "required": [
                        "entity_name",
                        "entity_type",
                        "field_name",
                        "value",
                        "quote_snippet",
                    ],
                },
            },
            "relationships": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "from_entity": {"type": "string"},
                        "from_type": {
                            "type": "string",
                            "enum": [
                                "player_character",
                                "party_member",
                                "npc",
                                "faction",
                                "place",
                                "world_lore",
                            ],
                        },
                        "relation_type": {
                            "type": "string",
                            "description": "One of: member_of, ally_of, enemy_of, located_in, owes_debt_to, serves, rules, guards, trades_with",
                        },
                        "to_entity": {"type": "string"},
                        "to_type": {
                            "type": "string",
                            "enum": [
                                "player_character",
                                "party_member",
                                "npc",
                                "faction",
                                "place",
                                "world_lore",
                            ],
                        },
                        "quote_snippet": {
                            "type": "string",
                            "description": "Exact quote from the text (max 200 chars) supporting this relationship.",
                        },
                    },
                    "required": [
                        "from_entity",
                        "from_type",
                        "relation_type",
                        "to_entity",
                        "to_type",
                        "quote_snippet",
                    ],
                },
            },
        },
        "required": ["facts", "relationships"],
    },
}


# ---------- Pass A: Entity Spotting ----------

_PASS_A_SYSTEM = """You are an entity extractor for D&D campaign session notes.

Given one or more passages from a player's session diary, identify ALL named entities.

Rules:
- Only extract entities that are EXPLICITLY mentioned by name in the text.
- Do NOT infer or guess entities that aren't named.
- Classify each entity into exactly one type: player_character, party_member, npc, faction, place, or world_lore.
- player_character = the narrator / the player writing the notes.
- party_member = other members of the adventuring party.
- npc = named characters not in the party.
- faction = named organizations, guilds, cults, armies.
- place = named locations (towns, dungeons, taverns, regions).
- world_lore = named events, prophecies, artifacts, deities, concepts.
- Include aliases if the text uses multiple names for the same entity.
- Return an empty list if no named entities are found."""


def extract_entities(passages: list[str]) -> list[EntityCandidate]:
    """Pass A: spot entities in passages using Claude."""
    if not settings.anthropic_api_key:
        return []

    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    text_block = "\n\n---\n\n".join(
        f"[Passage {i}]\n{p}" for i, p in enumerate(passages)
    )

    response = client.messages.create(
        model=_MODEL,
        max_tokens=2048,
        system=_PASS_A_SYSTEM,
        tools=[_ENTITY_TOOL],
        tool_choice={"type": "tool", "name": "report_entities"},
        messages=[
            {
                "role": "user",
                "content": f"Extract all named entities from these session note passages:\n\n{text_block}",
            }
        ],
    )

    for block in response.content:
        if block.type == "tool_use" and block.name == "report_entities":
            raw = block.input
            return [
                EntityCandidate(
                    type=e["type"],
                    name=e["name"],
                    aliases=e.get("aliases", []),
                )
                for e in raw.get("entities", [])
            ]

    return []


# ---------- Pass B: Facts & Relationships ----------

_PASS_B_SYSTEM = """You are a fact extractor for D&D campaign session notes.

Given passages and a list of known entities, extract EXPLICIT facts and relationships.

Rules:
- Only extract facts that are EXPLICITLY stated in the text. No inference.
- Do NOT infer class from abilities, or alignment beyond what is stated.
- alignment_to_party must be one of: ally, enemy, neutral, unknown — only if explicitly indicated.
- Every fact and relationship MUST include a quote_snippet: an exact quote from the text (max 200 chars).
- Trim quote_snippet to the most relevant portion if the sentence is long.
- For facts, use these field_name values where applicable:
  race, classes, location, alignment_to_party, status, general_description, entry, title, domain, goal, membership, notable_trait
- For relationships, use these relation_type values:
  member_of, ally_of, enemy_of, located_in, owes_debt_to, serves, rules, guards, trades_with
- Return empty lists if nothing can be explicitly extracted."""


def extract_facts_and_relationships(
    passages: list[str],
    known_entities: list[EntityCandidate],
) -> tuple[list[ExtractedFact], list[ExtractedRelationship]]:
    """Pass B: extract facts and relationships from passages."""
    if not settings.anthropic_api_key:
        return [], []

    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

    entity_summary = "\n".join(
        f"- {e.name} ({e.type})" + (f" aliases: {', '.join(e.aliases)}" if e.aliases else "")
        for e in known_entities
    )

    text_block = "\n\n---\n\n".join(
        f"[Passage {i}]\n{p}" for i, p in enumerate(passages)
    )

    response = client.messages.create(
        model=_MODEL,
        max_tokens=4096,
        system=_PASS_B_SYSTEM,
        tools=[_FACTS_TOOL],
        tool_choice={"type": "tool", "name": "report_facts_and_relationships"},
        messages=[
            {
                "role": "user",
                "content": (
                    f"Known entities:\n{entity_summary}\n\n"
                    f"Session passages:\n\n{text_block}\n\n"
                    "Extract all explicit facts and relationships."
                ),
            }
        ],
    )

    facts: list[ExtractedFact] = []
    relationships: list[ExtractedRelationship] = []

    for block in response.content:
        if block.type == "tool_use" and block.name == "report_facts_and_relationships":
            raw = block.input
            for f in raw.get("facts", []):
                facts.append(ExtractedFact(
                    entity_name=f["entity_name"],
                    entity_type=f["entity_type"],
                    field_name=f["field_name"],
                    value=f["value"],
                    quote_snippet=f["quote_snippet"][:200],
                ))
            for r in raw.get("relationships", []):
                relationships.append(ExtractedRelationship(
                    from_entity=r["from_entity"],
                    from_type=r["from_type"],
                    relation_type=r["relation_type"],
                    to_entity=r["to_entity"],
                    to_type=r["to_type"],
                    quote_snippet=r["quote_snippet"][:200],
                ))

    return facts, relationships


# ---------- Batch helper ----------

_BATCH_SIZE = 10


def extract_all(passages: list[str]) -> ExtractionResult:
    """Run Pass A then Pass B over all passages, batched."""
    all_entities: list[EntityCandidate] = []
    all_facts: list[ExtractedFact] = []
    all_relationships: list[ExtractedRelationship] = []

    # Pass A: batch passages for entity spotting
    for i in range(0, len(passages), _BATCH_SIZE):
        batch = passages[i : i + _BATCH_SIZE]
        entities = extract_entities(batch)
        all_entities.extend(entities)

    # Dedupe entity candidates by name (case-insensitive)
    seen: dict[str, EntityCandidate] = {}
    for e in all_entities:
        key = e.name.lower()
        if key in seen:
            # Merge aliases
            existing = seen[key]
            for alias in e.aliases:
                if alias.lower() not in [a.lower() for a in existing.aliases]:
                    existing.aliases.append(alias)
        else:
            seen[key] = e
    unique_entities = list(seen.values())

    # Pass B: batch passages for fact/relationship extraction
    for i in range(0, len(passages), _BATCH_SIZE):
        batch = passages[i : i + _BATCH_SIZE]
        facts, rels = extract_facts_and_relationships(batch, unique_entities)
        all_facts.extend(facts)
        all_relationships.extend(rels)

    return ExtractionResult(
        entities=unique_entities,
        facts=all_facts,
        relationships=all_relationships,
    )
