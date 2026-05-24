# D&D Session Notes

A local-first web app for tracking D&D campaign notes. Upload markdown session logs and the app uses Claude to automatically extract NPCs, locations, factions, and facts — building a browsable, searchable campaign wiki.

---

## What it does

### Upload & ingest
- Upload a `.md` session notes file through the UI
- The file is split into passages and stored in SQLite
- If an `ANTHROPIC_API_KEY` is configured, Claude runs two extraction passes:
  - **Pass A** — identifies named entities (NPCs, places, factions, etc.) and their type
  - **Pass B** — extracts structured facts and relationships from each passage
- Results are stored and FTS indexes are rebuilt automatically
- Upload is synchronous — the response includes ingestion stats (new records, facts added, etc.)

### Records
- All extracted entities become **Records** with a type: `npc`, `place`, `faction`, `player_character`, `party_member`, or `world_lore`
- Each record accumulates **Facts** (field/value pairs with source quotes) across sessions
- Records also track **Relationships** between entities (e.g. "Aldric serves The Iron Throne")
- You can apply **Overrides** to any field and optionally **lock** them — locked fields are never overwritten by future ingestion
- Records have a one-line summary and key fields derived from their facts

### Browse & search
- Browse all sessions and their ingestion status
- Browse all records, filterable by type or name
- View a record's full detail: facts sourced from specific sessions, overrides, and relationships
- Full-text search across records and session content (SQLite FTS5)

### No AI required to browse
Milestone 1 (local vault + UI) is fully functional without an API key. Records and sessions can be created manually. AI ingestion is additive.

---

## How to run

### With Docker (recommended)

```bash
# 1. Create a .env file (copy the example)
cp .env.example .env
# Add your Anthropic API key to .env:
#   ANTHROPIC_API_KEY=sk-ant-...

# 2. Build and start
docker compose up --build

# 3. Open http://localhost:8000
```

Data is persisted to `./data/campaign.sqlite` on your host machine.

### Local development

**Backend**

```bash
cd backend
pip install -e .
DATABASE_URL=sqlite:///./campaign.sqlite uvicorn app.main:app --reload --port 8000
```

**Frontend** (separate terminal)

```bash
cd frontend
npm install
npm run dev   # runs on http://localhost:5173, proxies /api to :8000
```

---

## API endpoints

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/sessions/upload` | Upload a `.md` file, run ingestion |
| `GET` | `/api/sessions` | List all sessions |
| `GET` | `/api/sessions/{id}` | Get session detail + raw markdown |
| `GET` | `/api/records` | List records (filter: `?type=npc&query=aldric`) |
| `POST` | `/api/records` | Create a record manually |
| `GET` | `/api/records/{id}` | Get record detail (facts, overrides, relationships) |
| `PATCH` | `/api/records/{id}/overrides` | Set/lock a field override |
| `GET` | `/api/search?q=...` | FTS search (scope: `records`, `sessions`, `all`) |

Interactive docs available at `http://localhost:8000/docs`.

---

## Project structure

```
backend/
  app/
    main.py          # FastAPI app, serves API + built frontend
    models.py        # SQLAlchemy models (Session, Passage, Record, Fact, Override, Relationship, RecordSummary)
    db.py            # Engine, session factory, FTS rebuild helpers
    id_gen.py        # Short prefixed IDs: npc_7K2F9, sess_A1B2C
    api/
      sessions.py    # Upload + list sessions
      records.py     # CRUD + override endpoints
      search.py      # FTS5 search
    ingestion/
      pipeline.py    # Orchestrates the full ingestion flow
      segment.py     # Splits markdown into passages
      extract.py     # Claude Pass A + Pass B extraction
      dedupe.py      # Resolves entity names → records (deduplication)
      summarise.py   # Recomputes one-line summaries + key fields
frontend/
  src/
    api.ts           # Typed API client
    pages/
      UploadPage.tsx
      SessionsPage.tsx
      RecordsPage.tsx
      RecordDetailPage.tsx
Dockerfile           # Multi-stage: Node build → Python serve
docker-compose.yml
```

---

## Milestones

| # | Description | Status |
|---|-------------|--------|
| M1 | Local vault + UI browsing (no AI required) | Complete |
| M2 | Claude ingestion (Pass A + Pass B) | Complete |
| M3 | Grounded Q&A UI | Pending |
| M4 | MCP server | Pending |
| M5 | Polish (dedup, filters, pagination) | Pending |
