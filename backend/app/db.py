import os
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker

from app.settings import settings
from app.models import Base

_db_path = settings.database_url.split("sqlite:///")[-1]
_db_dir = os.path.dirname(_db_path)
if _db_dir:
    os.makedirs(_db_dir, exist_ok=True)

engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False},
    echo=False,
)


@event.listens_for(engine, "connect")
def _enable_sqlite_features(dbapi_conn, _connection_record):
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def init_db():
    """Create all tables and FTS virtual tables."""
    Base.metadata.create_all(bind=engine)
    _create_fts_tables()


def _create_fts_tables():
    """Create FTS5 virtual tables if they don't already exist."""
    with engine.connect() as conn:
        conn.execute(text(
            "CREATE VIRTUAL TABLE IF NOT EXISTS session_fts "
            "USING fts5(raw_markdown, content='session', content_rowid='rowid')"
        ))
        conn.execute(text(
            "CREATE VIRTUAL TABLE IF NOT EXISTS record_fts "
            "USING fts5(canonical_name, aliases, summary_1l, content='', tokenize='unicode61')"
        ))
        conn.commit()


def rebuild_session_fts(conn):
    """Rebuild the session FTS index. Call after ingestion."""
    conn.execute(text("DELETE FROM session_fts"))
    conn.execute(text(
        "INSERT INTO session_fts(rowid, raw_markdown) "
        "SELECT rowid, raw_markdown FROM session"
    ))
    conn.commit()


def rebuild_record_fts(conn):
    """Rebuild the record FTS index. Call after ingestion."""
    conn.execute(text("DELETE FROM record_fts"))
    conn.execute(text(
        "INSERT INTO record_fts(rowid, canonical_name, aliases, summary_1l) "
        "SELECT rowid, r.canonical_name, r.aliases_json, COALESCE(rs.summary_1l, '') "
        "FROM record r LEFT JOIN record_summary rs ON r.id = rs.record_id"
    ))
    conn.commit()


def get_db():
    """FastAPI dependency for DB sessions."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
