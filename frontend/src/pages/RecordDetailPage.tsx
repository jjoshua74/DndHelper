import { useEffect, useState } from "react";
import { useParams, Link } from "react-router-dom";
import { getRecord, updateOverride, type RecordDetail } from "../api";

export default function RecordDetailPage() {
  const { recordId } = useParams<{ recordId: string }>();
  const [record, setRecord] = useState<RecordDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [editField, setEditField] = useState<string | null>(null);
  const [editValue, setEditValue] = useState("");

  const fetchRecord = () => {
    if (!recordId) return;
    setLoading(true);
    getRecord(recordId)
      .then(setRecord)
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    fetchRecord();
  }, [recordId]);

  const handleSaveOverride = async (fieldName: string) => {
    if (!recordId) return;
    const existing = record?.overrides[fieldName];
    await updateOverride(recordId, {
      field_name: fieldName,
      value: editValue,
      is_locked: existing?.is_locked ?? false,
    });
    setEditField(null);
    fetchRecord();
  };

  const handleToggleLock = async (fieldName: string) => {
    if (!recordId || !record) return;
    const existing = record.overrides[fieldName];
    if (!existing) return;
    await updateOverride(recordId, {
      field_name: fieldName,
      value: existing.value,
      is_locked: !existing.is_locked,
    });
    fetchRecord();
  };

  if (loading) return <p>Loading...</p>;
  if (!record) return <p>Record not found.</p>;

  // Collect all field names from facts + overrides
  const allFields = new Set<string>();
  record.facts.forEach((f) => allFields.add(f.field_name));
  Object.keys(record.overrides).forEach((k) => allFields.add(k));

  return (
    <div>
      <Link to="/records" style={{ fontSize: "0.9rem", color: "var(--color-text-muted)" }}>
        &larr; Back to Records
      </Link>

      <div style={{ marginTop: "1rem" }}>
        <h2>{record.name}</h2>
        <span
          style={{
            display: "inline-block",
            padding: "0.15rem 0.5rem",
            background: "var(--color-accent)",
            borderRadius: "4px",
            fontSize: "0.85rem",
            marginBottom: "1rem",
          }}
        >
          {record.type}
        </span>
        {record.summary_1l && (
          <p style={{ color: "var(--color-text-muted)", marginBottom: "1rem" }}>{record.summary_1l}</p>
        )}
      </div>

      {/* Fields & Overrides */}
      <section style={{ marginBottom: "2rem" }}>
        <h3 style={{ marginBottom: "0.5rem" }}>Fields</h3>
        {allFields.size === 0 ? (
          <p style={{ color: "var(--color-text-muted)" }}>No facts or overrides yet.</p>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
            {[...allFields].sort().map((field) => {
              const override = record.overrides[field];
              const facts = record.facts.filter((f) => f.field_name === field);
              const displayValue = override ? override.value : facts[0]?.value ?? "";

              return (
                <div
                  key={field}
                  style={{
                    background: "var(--color-surface)",
                    padding: "0.75rem 1rem",
                    borderRadius: "8px",
                    border: "1px solid var(--color-border)",
                  }}
                >
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                    <div>
                      <strong>{field}</strong>
                      {override?.is_locked && (
                        <span style={{ marginLeft: "0.5rem", fontSize: "0.8rem", color: "#ffa726" }}>locked</span>
                      )}
                    </div>
                    <div style={{ display: "flex", gap: "0.25rem" }}>
                      {override && (
                        <button
                          onClick={() => handleToggleLock(field)}
                          style={{
                            background: "transparent",
                            border: "1px solid var(--color-border)",
                            color: "var(--color-text-muted)",
                            padding: "0.2rem 0.5rem",
                            borderRadius: "4px",
                            fontSize: "0.8rem",
                          }}
                        >
                          {override.is_locked ? "Unlock" : "Lock"}
                        </button>
                      )}
                      <button
                        onClick={() => {
                          setEditField(field);
                          setEditValue(displayValue);
                        }}
                        style={{
                          background: "transparent",
                          border: "1px solid var(--color-border)",
                          color: "var(--color-text-muted)",
                          padding: "0.2rem 0.5rem",
                          borderRadius: "4px",
                          fontSize: "0.8rem",
                        }}
                      >
                        Edit
                      </button>
                    </div>
                  </div>

                  {editField === field ? (
                    <div style={{ marginTop: "0.5rem", display: "flex", gap: "0.5rem" }}>
                      <input
                        value={editValue}
                        onChange={(e) => setEditValue(e.target.value)}
                        style={{
                          flex: 1,
                          padding: "0.4rem",
                          borderRadius: "4px",
                          background: "var(--color-bg)",
                          color: "var(--color-text)",
                          border: "1px solid var(--color-border)",
                        }}
                      />
                      <button
                        onClick={() => handleSaveOverride(field)}
                        style={{
                          background: "var(--color-primary)",
                          color: "#fff",
                          border: "none",
                          padding: "0.4rem 0.75rem",
                          borderRadius: "4px",
                        }}
                      >
                        Save
                      </button>
                      <button
                        onClick={() => setEditField(null)}
                        style={{
                          background: "transparent",
                          border: "1px solid var(--color-border)",
                          color: "var(--color-text-muted)",
                          padding: "0.4rem 0.75rem",
                          borderRadius: "4px",
                        }}
                      >
                        Cancel
                      </button>
                    </div>
                  ) : (
                    <p style={{ marginTop: "0.25rem" }}>{displayValue || <em style={{ color: "var(--color-text-muted)" }}>empty</em>}</p>
                  )}

                  {/* Show evidence */}
                  {facts.length > 0 && (
                    <details style={{ marginTop: "0.5rem" }}>
                      <summary style={{ color: "var(--color-text-muted)", fontSize: "0.85rem", cursor: "pointer" }}>
                        {facts.length} citation{facts.length > 1 ? "s" : ""}
                      </summary>
                      {facts.map((f) => (
                        <p
                          key={f.id}
                          style={{
                            fontSize: "0.85rem",
                            color: "var(--color-text-muted)",
                            borderLeft: "2px solid var(--color-accent)",
                            paddingLeft: "0.5rem",
                            marginTop: "0.25rem",
                          }}
                        >
                          &ldquo;{f.quote_snippet}&rdquo;
                          <span style={{ opacity: 0.6 }}> (session {f.session_id})</span>
                        </p>
                      ))}
                    </details>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* Relationships */}
      {record.relationships.length > 0 && (
        <section>
          <h3 style={{ marginBottom: "0.5rem" }}>Relationships</h3>
          <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
            {record.relationships.map((rel) => (
              <div
                key={rel.id}
                style={{
                  background: "var(--color-surface)",
                  padding: "0.5rem 1rem",
                  borderRadius: "8px",
                  border: "1px solid var(--color-border)",
                  fontSize: "0.9rem",
                }}
              >
                <strong>{rel.relation_type}</strong>{" "}
                <Link to={`/records/${rel.related_record_id}`}>{rel.related_record_id}</Link>
                {rel.quote_snippet && (
                  <p style={{ color: "var(--color-text-muted)", fontSize: "0.85rem", marginTop: "0.25rem" }}>
                    &ldquo;{rel.quote_snippet}&rdquo;
                  </p>
                )}
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
