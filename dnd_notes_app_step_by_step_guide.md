# Step-by-Step Implementation Guide (Coding Agent)

This guide is a practical build order for implementing the **D&D Session Notes Web App + MCP Server** (player-focused, single-campaign, local-first, Docker, token-efficient MCP outputs).

> Deliverable targets:
> - One-command run via `docker compose up`
> - Web UI for uploading notes + browsing records
> - Claude-backed ingestion + grounded Q&A
> - MCP server endpoints with thin outputs

---

## 0) Prereqs & constraints (lock these in)

- Single campaign only (one DB file).
- Notes are unstructured diary text (no headings).
- Strictly grounded answers (no speculation).
- MCP tools must return **minimal** payloads (RecordCards) and only fetch details explicitly.
- Types:
  - `player_character`, `party_member`, `npc`, `faction`, `place`, `world_lore`
- Alignment field is **relationship-to-party only**: `ally|enemy|neutral|unknown`.
- Add `race` to party members + NPCs.
- Web app holds full details; MCP remains thin.

---

## 1) Create repo + baseline structure

### 1.1 Repo layout (suggested)

```
repo/
  docker-compose.yml
  Dockerfile
  .env.example
  backend/
    app/
      main.py
      settings.py
      db.py
      models.py
      migrations/
      ingestion/
        segment.py
        extract.py
        dedupe.py
        summarise.py
      qa/
        retrieve.py
        answer.py
      mcp/
        server.py
        tools.py
      api/
        sessions.py
        records.py
        search.py
    pyproject.toml
  frontend/
    package.json
    vite.config.ts
    src/
      main.tsx
      App.tsx
      pages/
      components/
  data/   (mounted volume for sqlite; keep out of git)
```

### 1.2 Choose core libs (backend)

- FastAPI + Uvicorn
- SQLAlchemy (or sqlmodel) + Alembic migrations
- SQLite (FTS5 enabled)
- Anthropic Python SDK (`anthropic`)
- MCP Python SDK (server)

---

## 2) Docker: single command runtime

### 2.1 Dockerfile (single service)

- Build frontend in a build stage
- Copy frontend build into backend image
- Run one process: `uvicorn app.main:app ...`

### 2.2 docker-compose.yml

- One service
- Mount `./data:/data`
- Load `.env` for Claude key (optional)
- Expose one port (e.g. 8000)

### 2.3 Acceptance check

- `docker compose up` starts API + serves UI static files.
- DB persists in `./data/campaign.sqlite`.

---

## 3) Database schema + migrations

### 3.1 Implement tables (see plan)

Minimum tables:

- `session(id, date, filename, raw_markdown, ingestion_status, created_at)`
  - `ingestion_status TEXT DEFAULT 'pending'` — values: `pending|processing|complete|failed`
- `passage(id, session_id, passage_index, text)`
- `record(id, type, canonical_name, aliases_json, possible_duplicate, created_at, updated_at)`
- `fact(id, record_id, field_name, value, session_id, passage_id, quote_snippet)`
- `override(id, record_id, field_name, value, is_locked, updated_at)`
- `relationship(id, from_record_id, relation_type, to_record_id, session_id, passage_id, quote_snippet)`

Also add computed/materialized table:

- `record_summary(record_id, summary_1l, key_fields_json, updated_session_date)`

### 3.2 Full-text search (FTS5)

Add FTS virtual tables for fast discovery:

- `session_fts` (raw_markdown)
- `record_fts` (canonical_name, aliases, summary_1l, maybe notes fields)

Populate FTS via explicit rebuild calls at end of each ingestion run (not row-level triggers — simpler and less fragile with SQLAlchemy).

### 3.3 ID format

Use short IDs to reduce tokens:
- e.g. `npc_7K2F9`, `place_3M1QX`, etc.
- Prefix with type for readability and safety.

---

## 4) Backend API endpoints (web app needs these)

### 4.1 Sessions

- `POST /api/sessions/upload`
  - multipart upload `.md`
  - server picks date from filename if parseable (expected format: `YYYY-MM-DD_slug.md`, e.g. `2024-01-15_session3.md`), else default to “today” and allow UI edit later
- `GET /api/sessions`
- `GET /api/sessions/{id}`

### 4.2 Records

- `GET /api/records?type=npc&query=...`
- `GET /api/records/{type}/{id}` (full details for UI)
- `PATCH /api/records/{type}/{id}/overrides`
  - set field value, toggle lock
- `POST /api/records/merge` (optional early; can come later)

### 4.3 Q&A

- `POST /api/ask`
  - returns grounded answer + citations + suggested records
  - uses same engine as MCP `answer_question_grounded`

---

## 5) Ingestion pipeline (unstructured notes)

Implement ingestion as a job triggered by upload.

### 5.1 Segment into passages

File: `backend/app/ingestion/segment.py`

Algorithm:
- split on blank lines
- enforce max length per passage (characters or tokens approximation)
- save passages with `(session_id, passage_index, text)`

### 5.2 Entity spotting (Pass A)

File: `backend/app/ingestion/extract.py`

Use Claude with a strict JSON schema to return:
- candidates: `{type, name, aliases?}`
- no facts yet (keep this pass cheap)
- require: “only things explicitly mentioned”

If no API key:
- skip extraction entirely; store session + passages only
- allow manual record creation in UI (covered by Milestone 1)

### 5.3 Facts & relationships extraction (Pass B)

Process per-passage for accurate citation tracking; batch in groups of ~10 passages per API call to reduce costs:
- Extract facts only if explicit:
  - `race`, `classes`, `location`, `alignment_to_party`, `status`, `general_description`, `entry`, etc.
- Extract relationships only if explicit:
  - `member_of`, `ally_of`, `enemy_of`, `located_in`, `owes_debt_to`, etc.
- Every extracted fact/relationship must include:
  - `quote_snippet` (trim to ~200 chars)
  - `passage_id`
  - `session_id`

**No inference rule**:
- Do not infer class from abilities
- Do not infer alignment beyond ally/enemy/neutral/unknown unless notes state it

### 5.4 Deduping & upserts

File: `backend/app/ingestion/dedupe.py`

Rules:
- merge automatically if exact canonical match or alias match within same type
- else create new record, set `possible_duplicate=True` flag on the record
- defer separate duplicate review table/UI to Milestone 5; compute matches on-demand when reviewing

### 5.5 Apply overrides + compute materialized summary

File: `backend/app/ingestion/summarise.py`

- Compute `record_summary.summary_1l` (<=160 chars), freeform, grounded in stored facts only
- Compute `key_fields_json` from override-applied values (bounded set per type)
- Update `updated_session_date` as last session where record was mentioned/updated

---

## 6) Retrieval + grounded answering (shared by UI + MCP)

### 6.1 Retrieval layer

File: `backend/app/qa/retrieve.py`

Input: question
Output: bundle of:
- top relevant records (by FTS + simple scoring)
- relevant facts + relationships for those records
- top relevant passages (optional, but bounded)

Keep token usage low by default:
- retrieve small set (e.g. 6–10 records)
- retrieve small number of facts per record (e.g. <=10)
- retrieve only necessary snippets

### 6.2 Answering layer

File: `backend/app/qa/answer.py`

Implement `answer_question_grounded` response shape:

- `answer_brief` (2–6 sentences)
- `claims[]` (<=6)
  - `claim_text`
  - `citation` (1 snippet each)
- `suggested_records[]` (RecordCard, <=6)
- `missing_info?`

Prompt rules:
- Strictly grounded in provided context only
- If not supported, say “Not found in your notes so far.”
- Each claim must have exactly one citation snippet (bounded length)

---

## 7) MCP server (thin tools, typed resources)

### 7.1 Choose transport

Expose MCP via HTTP/SSE endpoints **from the same FastAPI app**.

### 7.2 Implement RecordCard utilities

File: `backend/app/mcp/tools.py`

RecordCard fields:
- `id, type, name, summary_1l, key_fields (bounded), updated_session_date?`

### 7.3 Implement MCP tools

File: `backend/app/mcp/tools.py` (or similar)

Tools:
1. `search_records(query, type?, limit=8)` → `RecordCard[]`
2. `list_records(type, limit=50, cursor?)` → `RecordCard[] + next_cursor?`
3. `get_record_card(type, id)` → `RecordCard + top_links(max5)`
4. `get_record_details(type, id, max_facts=10, max_relationships=10, max_mentions=10)` → bounded details w/ citations
5. `answer_question_grounded(question, max_candidates=6, max_claims=6)` → brief answer + claims + citations + RecordCards

### 7.4 Implement MCP resources (typed URIs)

Resources:
- `campaign://npc/{id}`
- `campaign://place/{id}`
- `campaign://faction/{id}`
- `campaign://party_member/{id}`
- `campaign://player_character/{id}`
- `campaign://world_lore/{id}`

Collections:
- `campaign://npc`
- `campaign://place`
- etc.

Ensure resources return **minimal** by default:
- collection returns RecordCards
- detail resource returns `get_record_details`-like bounded payload

---

## 8) Frontend (minimal but complete)

### 8.1 Pages

- Upload Session
- Ask
- All Resources (tabs by type + filters)
- Record Detail (full facts + citations + overrides + relationships)
- Duplicate Review (optional early; can be milestone 2+)

### 8.2 Upload flow

- Choose `.md`
- POST to `/api/sessions/upload`
- Show ingestion result:
  - new records count
  - updated records count
  - possible duplicates count

### 8.3 Overrides UX

On record detail:
- each key field shows current value
- edit input
- lock toggle
- “show evidence” (citations/snippets)

---

## 9) Token minimization enforcement (server-side caps)

Hard caps (enforce in code):
- `summary_1l` <= 160 chars
- citation snippet <= 200 chars
- tool list limits (8/50 defaults)
- `answer_question_grounded` claims <= 6
- `get_record_details` max_* defaults (10) and absolute max (e.g. 25)

Avoid returning raw markdown through MCP unless explicitly requested.

---

## 10) Milestones & acceptance tests

### Milestone 1: Local vault + UI browsing (no Claude required)
- Upload `.md`, store session, passages
- Create/edit records manually
- Browse All Resources + Record Detail
- Persistence via sqlite volume

Acceptance:
- Restart docker → data persists.
- UI loads and shows sessions + records.

### Milestone 2: Claude ingestion (Pass A + Pass B)
- Auto-create records from unstructured notes
- Store facts/relationships with citations
- Generate 1-line summaries

Acceptance:
- Upload a diary-like session file → NPCs/Places/Factions appear with citations.

### Milestone 3: Grounded Q&A (UI)
- `/api/ask` returns brief grounded answer + 1 snippet per claim

Acceptance:
- Ask “Who can help us?” → returns suggestions + citations OR “not found”.

### Milestone 4: MCP server (same process)
- Implement all tools/resources
- Validate tool payload sizes

Acceptance:
- MCP client can call `search_records` and `answer_question_grounded` successfully.

### Milestone 5: Polish
- Duplicate review + merging
- Better filters, pagination, export/import

---

## 11) Agent checklist (don’t skip)

- [ ] Enforce strict grounding (no speculation) in prompts and server validation.
- [ ] Enforce all token caps server-side.
- [ ] Ensure type safety: every record has a type; tools require/return types.
- [ ] Ensure overrides/locks cannot be overwritten by ingestion (silently skip locked fields; include `locked_fields_skipped` count in ingestion result).
- [ ] Ensure each claim in answers has exactly one citation snippet.
- [ ] Ensure `docker compose up` starts everything.
- [ ] Persist sqlite DB via mounted volume.
