import { useEffect, useState } from "react";
import { listSessions, type SessionCard } from "../api";

export default function SessionsPage() {
  const [sessions, setSessions] = useState<SessionCard[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    listSessions()
      .then(setSessions)
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <p>Loading...</p>;

  return (
    <div>
      <h2>Sessions</h2>
      {sessions.length === 0 ? (
        <p style={{ color: "var(--color-text-muted)" }}>No sessions yet. Upload one to get started.</p>
      ) : (
        <table style={{ width: "100%", borderCollapse: "collapse" }}>
          <thead>
            <tr style={{ borderBottom: "1px solid var(--color-border)", textAlign: "left" }}>
              <th style={{ padding: "0.5rem" }}>Date</th>
              <th style={{ padding: "0.5rem" }}>Filename</th>
              <th style={{ padding: "0.5rem" }}>Status</th>
            </tr>
          </thead>
          <tbody>
            {sessions.map((s) => (
              <tr key={s.id} style={{ borderBottom: "1px solid var(--color-border)" }}>
                <td style={{ padding: "0.5rem" }}>{s.date}</td>
                <td style={{ padding: "0.5rem" }}>{s.filename}</td>
                <td style={{ padding: "0.5rem" }}>
                  <span
                    style={{
                      padding: "0.15rem 0.5rem",
                      borderRadius: "4px",
                      fontSize: "0.85rem",
                      background:
                        s.ingestion_status === "complete"
                          ? "#1b5e20"
                          : s.ingestion_status === "failed"
                            ? "#b71c1c"
                            : "var(--color-accent)",
                    }}
                  >
                    {s.ingestion_status}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
