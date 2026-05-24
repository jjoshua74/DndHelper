const BASE = "/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, init);
  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(body.detail || res.statusText);
  }
  return res.json();
}

// Sessions
export const listSessions = () => request<SessionCard[]>("/sessions");
export const getSession = (id: string) => request<SessionDetail>(`/sessions/${id}`);
export const uploadSession = (file: File) => {
  const form = new FormData();
  form.append("file", file);
  return request<UploadResult>("/sessions/upload", { method: "POST", body: form });
};

// Records
export const listRecords = (type?: string, query?: string) => {
  const params = new URLSearchParams();
  if (type) params.set("type", type);
  if (query) params.set("query", query);
  return request<RecordCard[]>(`/records?${params}`);
};
export const getRecord = (id: string) => request<RecordDetail>(`/records/${id}`);
export const createRecord = (body: { type: string; canonical_name: string; aliases?: string[] }) =>
  request<RecordCard>("/records", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
export const updateOverride = (recordId: string, body: { field_name: string; value: string; is_locked: boolean }) =>
  request(`/records/${recordId}/overrides`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

// Search
export const searchFts = (q: string, scope?: string) => {
  const params = new URLSearchParams({ q });
  if (scope) params.set("scope", scope);
  return request<SearchResult>(`/search?${params}`);
};

// Types
export interface SessionCard {
  id: string;
  date: string;
  filename: string;
  ingestion_status: string;
  created_at: string;
}

export interface SessionDetail extends SessionCard {
  raw_markdown: string;
  passage_count: number;
}

export interface IngestionInfo {
  new_records: number;
  updated_records: number;
  facts_added: number;
  relationships_added: number;
  locked_fields_skipped: number;
}

export interface UploadResult {
  session_id: string;
  date: string;
  filename: string;
  passage_count: number;
  ingestion_status: string;
  ingestion: IngestionInfo | null;
}

export interface RecordCard {
  id: string;
  type: string;
  name: string;
  aliases: string[];
  possible_duplicate: boolean;
  summary_1l: string;
  key_fields: Record<string, string>;
  updated_session_date: string | null;
}

export interface FactEntry {
  id: number;
  field_name: string;
  value: string;
  session_id: string;
  passage_id: number | null;
  quote_snippet: string;
}

export interface RelationshipEntry {
  id: number;
  direction: string;
  relation_type: string;
  related_record_id: string;
  session_id: string;
  quote_snippet: string;
}

export interface RecordDetail extends RecordCard {
  facts: FactEntry[];
  overrides: Record<string, { value: string; is_locked: boolean }>;
  relationships: RelationshipEntry[];
}

export interface SearchResult {
  records: { rowid: number; name: string; aliases: string; summary: string }[];
  sessions: { rowid: number; snippet: string }[];
}
