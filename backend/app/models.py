from datetime import datetime

from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Boolean,
)
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


# ---------- Session & Passages ----------

class Session(Base):
    __tablename__ = "session"

    id = Column(String, primary_key=True)  # e.g. "sess_A1B2C"
    date = Column(String, nullable=False)  # ISO date string
    filename = Column(String, nullable=False)
    raw_markdown = Column(Text, nullable=False, default="")
    ingestion_status = Column(String, nullable=False, default="pending")
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    passages = relationship("Passage", back_populates="session", cascade="all, delete-orphan")


class Passage(Base):
    __tablename__ = "passage"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String, ForeignKey("session.id"), nullable=False)
    passage_index = Column(Integer, nullable=False)
    text = Column(Text, nullable=False)

    session = relationship("Session", back_populates="passages")

    __table_args__ = (
        Index("ix_passage_session", "session_id"),
    )


# ---------- Records ----------

RECORD_TYPES = ("player_character", "party_member", "npc", "faction", "place", "world_lore")
ALIGNMENT_VALUES = ("ally", "enemy", "neutral", "unknown")


class Record(Base):
    __tablename__ = "record"

    id = Column(String, primary_key=True)  # e.g. "npc_7K2F9"
    type = Column(String, nullable=False, index=True)
    canonical_name = Column(String, nullable=False)
    aliases_json = Column(Text, nullable=False, default="[]")  # JSON array of strings
    possible_duplicate = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    facts = relationship("Fact", back_populates="record", cascade="all, delete-orphan")
    overrides = relationship("Override", back_populates="record", cascade="all, delete-orphan")
    summary = relationship("RecordSummary", back_populates="record", uselist=False, cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_record_type_name", "type", "canonical_name"),
    )


class Fact(Base):
    __tablename__ = "fact"

    id = Column(Integer, primary_key=True, autoincrement=True)
    record_id = Column(String, ForeignKey("record.id"), nullable=False)
    field_name = Column(String, nullable=False)
    value = Column(Text, nullable=False)
    session_id = Column(String, ForeignKey("session.id"), nullable=False)
    passage_id = Column(Integer, ForeignKey("passage.id"), nullable=True)
    quote_snippet = Column(String(200), nullable=False, default="")

    record = relationship("Record", back_populates="facts")

    __table_args__ = (
        Index("ix_fact_record", "record_id"),
    )


class Override(Base):
    __tablename__ = "override"

    id = Column(Integer, primary_key=True, autoincrement=True)
    record_id = Column(String, ForeignKey("record.id"), nullable=False)
    field_name = Column(String, nullable=False)
    value = Column(Text, nullable=False)
    is_locked = Column(Boolean, nullable=False, default=False)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    record = relationship("Record", back_populates="overrides")

    __table_args__ = (
        Index("ix_override_record_field", "record_id", "field_name", unique=True),
    )


class Relationship(Base):
    __tablename__ = "relationship"

    id = Column(Integer, primary_key=True, autoincrement=True)
    from_record_id = Column(String, ForeignKey("record.id"), nullable=False)
    relation_type = Column(String, nullable=False)
    to_record_id = Column(String, ForeignKey("record.id"), nullable=False)
    session_id = Column(String, ForeignKey("session.id"), nullable=False)
    passage_id = Column(Integer, ForeignKey("passage.id"), nullable=True)
    quote_snippet = Column(String(200), nullable=False, default="")

    from_record = relationship("Record", foreign_keys=[from_record_id])
    to_record = relationship("Record", foreign_keys=[to_record_id])

    __table_args__ = (
        Index("ix_relationship_from", "from_record_id"),
        Index("ix_relationship_to", "to_record_id"),
    )


# ---------- Materialized Summary ----------

class RecordSummary(Base):
    __tablename__ = "record_summary"

    record_id = Column(String, ForeignKey("record.id"), primary_key=True)
    summary_1l = Column(String(160), nullable=False, default="")
    key_fields_json = Column(Text, nullable=False, default="{}")
    updated_session_date = Column(String, nullable=True)

    record = relationship("Record", back_populates="summary")
