import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { listRecords, createRecord, type RecordCard } from "../api";

const TYPES = ["player_character", "party_member", "npc", "faction", "place", "world_lore"] as const;

export default function RecordsPage() {
  const [records, setRecords] = useState<RecordCard[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeType, setActiveType] = useState<string>("");
  const [searchQuery, setSearchQuery] = useState("");

  // Create record form
  const [showCreate, setShowCreate] = useState(false);
  const [newName, setNewName] = useState("");
  const [newType, setNewType] = useState<string>("npc");

  const fetchRecords = () => {
    setLoading(true);
    listRecords(activeType || undefined, searchQuery || undefined)
      .then(setRecords)
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    fetchRecords();
  }, [activeType]);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    fetchRecords();
  };

  const handleCreate = async () => {
    if (!newName.trim()) return;
    await createRecord({ type: newType, canonical_name: newName.trim() });
    setNewName("");
    setShowCreate(false);
    fetchRecords();
  };

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem" }}>
        <h2>Records</h2>
        <button
          onClick={() => setShowCreate(!showCreate)}
          style={{
            background: "var(--color-primary)",
            color: "#fff",
            border: "none",
            padding: "0.4rem 1rem",
            borderRadius: "6px",
          }}
        >
          + New Record
        </button>
      </div>

      {showCreate && (
        <div
          style={{
            background: "var(--color-surface)",
            padding: "1rem",
            borderRadius: "8px",
            border: "1px solid var(--color-border)",
            marginBottom: "1rem",
            display: "flex",
            gap: "0.5rem",
            alignItems: "center",
          }}
        >
          <select
            value={newType}
            onChange={(e) => setNewType(e.target.value)}
            style={{ padding: "0.4rem", borderRadius: "4px", background: "var(--color-bg)", color: "var(--color-text)", border: "1px solid var(--color-border)" }}
          >
            {TYPES.map((t) => (
              <option key={t} value={t}>{t}</option>
            ))}
          </select>
          <input
            placeholder="Name"
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
            style={{ padding: "0.4rem", borderRadius: "4px", background: "var(--color-bg)", color: "var(--color-text)", border: "1px solid var(--color-border)", flex: 1 }}
          />
          <button onClick={handleCreate} style={{ background: "var(--color-accent)", color: "#fff", border: "none", padding: "0.4rem 1rem", borderRadius: "6px" }}>
            Create
          </button>
        </div>
      )}

      {/* Type filter tabs */}
      <div style={{ display: "flex", gap: "0.25rem", marginBottom: "1rem", flexWrap: "wrap" }}>
        <button
          onClick={() => setActiveType("")}
          style={{
            padding: "0.3rem 0.75rem",
            borderRadius: "4px",
            border: "1px solid var(--color-border)",
            background: activeType === "" ? "var(--color-accent)" : "transparent",
            color: "var(--color-text)",
          }}
        >
          All
        </button>
        {TYPES.map((t) => (
          <button
            key={t}
            onClick={() => setActiveType(t)}
            style={{
              padding: "0.3rem 0.75rem",
              borderRadius: "4px",
              border: "1px solid var(--color-border)",
              background: activeType === t ? "var(--color-accent)" : "transparent",
              color: "var(--color-text)",
            }}
          >
            {t}
          </button>
        ))}
      </div>

      {/* Search */}
      <form onSubmit={handleSearch} style={{ marginBottom: "1rem", display: "flex", gap: "0.5rem" }}>
        <input
          placeholder="Search records..."
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          style={{ padding: "0.4rem", borderRadius: "4px", background: "var(--color-bg)", color: "var(--color-text)", border: "1px solid var(--color-border)", flex: 1 }}
        />
        <button type="submit" style={{ background: "var(--color-accent)", color: "#fff", border: "none", padding: "0.4rem 1rem", borderRadius: "6px" }}>
          Search
        </button>
      </form>

      {loading ? (
        <p>Loading...</p>
      ) : records.length === 0 ? (
        <p style={{ color: "var(--color-text-muted)" }}>No records found.</p>
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
          {records.map((r) => (
            <Link
              key={r.id}
              to={`/records/${r.id}`}
              style={{
                display: "block",
                background: "var(--color-surface)",
                padding: "0.75rem 1rem",
                borderRadius: "8px",
                border: "1px solid var(--color-border)",
                textDecoration: "none",
                color: "var(--color-text)",
              }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <div>
                  <strong>{r.name}</strong>
                  <span style={{ color: "var(--color-text-muted)", fontSize: "0.85rem", marginLeft: "0.5rem" }}>
                    {r.type}
                  </span>
                </div>
                {r.possible_duplicate && (
                  <span style={{ color: "#ffa726", fontSize: "0.8rem" }}>possible duplicate</span>
                )}
              </div>
              {r.summary_1l && (
                <p style={{ color: "var(--color-text-muted)", fontSize: "0.9rem", marginTop: "0.25rem" }}>
                  {r.summary_1l}
                </p>
              )}
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
