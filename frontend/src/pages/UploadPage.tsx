import { useState } from "react";
import { uploadSession, type UploadResult } from "../api";

export default function UploadPage() {
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [result, setResult] = useState<UploadResult | null>(null);
  const [error, setError] = useState("");

  const handleUpload = async () => {
    if (!file) return;
    setUploading(true);
    setError("");
    setResult(null);
    try {
      const res = await uploadSession(file);
      setResult(res);
      setFile(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Upload failed");
    } finally {
      setUploading(false);
    }
  };

  return (
    <div>
      <h2>Upload Session Notes</h2>
      <p style={{ color: "var(--color-text-muted)", marginBottom: "1rem" }}>
        Upload a <code>.md</code> file with your session notes. Use format{" "}
        <code>YYYY-MM-DD_slug.md</code> for automatic date detection.
      </p>

      <div style={{ display: "flex", gap: "0.5rem", alignItems: "center", marginBottom: "1rem" }}>
        <input
          type="file"
          accept=".md"
          onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          style={{ color: "var(--color-text)" }}
        />
        <button
          onClick={handleUpload}
          disabled={!file || uploading}
          style={{
            background: "var(--color-primary)",
            color: "#fff",
            border: "none",
            padding: "0.5rem 1.25rem",
            borderRadius: "6px",
            opacity: !file || uploading ? 0.5 : 1,
          }}
        >
          {uploading ? "Uploading..." : "Upload"}
        </button>
      </div>

      {error && <p style={{ color: "#f44" }}>{error}</p>}

      {result && (
        <div
          style={{
            background: "var(--color-surface)",
            padding: "1rem",
            borderRadius: "8px",
            border: "1px solid var(--color-border)",
          }}
        >
          <p>Session created: <strong>{result.session_id}</strong></p>
          <p>Date: {result.date}</p>
          <p>Passages: {result.passage_count}</p>
          <p>
            Status:{" "}
            <span
              style={{
                padding: "0.15rem 0.5rem",
                borderRadius: "4px",
                fontSize: "0.85rem",
                background:
                  result.ingestion_status === "complete"
                    ? "#1b5e20"
                    : result.ingestion_status === "failed"
                      ? "#b71c1c"
                      : "var(--color-accent)",
              }}
            >
              {result.ingestion_status}
            </span>
          </p>
          {result.ingestion && (
            <div style={{ marginTop: "0.75rem", borderTop: "1px solid var(--color-border)", paddingTop: "0.75rem" }}>
              <p>New records: <strong>{result.ingestion.new_records}</strong></p>
              <p>Updated records: <strong>{result.ingestion.updated_records}</strong></p>
              <p>Facts added: <strong>{result.ingestion.facts_added}</strong></p>
              <p>Relationships added: <strong>{result.ingestion.relationships_added}</strong></p>
              {result.ingestion.locked_fields_skipped > 0 && (
                <p style={{ color: "#ffa726" }}>
                  Locked fields skipped: {result.ingestion.locked_fields_skipped}
                </p>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
