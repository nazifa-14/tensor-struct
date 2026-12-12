"use client";

export interface GeometryDraftState {
  zoneName: string;
  width_m: number;
  depth_m: number;
  ceiling_height_m: number;
  wwr_pct: number;
  isConfirmed: boolean;
}

interface GeometryEditorProps {
  draft: GeometryDraftState;
  onChange: (next: GeometryDraftState) => void;
}

export function GeometryEditor({ draft, onChange }: GeometryEditorProps) {
  const floorArea_m2 = draft.width_m * draft.depth_m;
  const volume_m3 = floorArea_m2 * draft.ceiling_height_m;

  return (
    <section className="card">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.75rem" }}>
        <h2 style={{ margin: 0, fontSize: "1.05rem" }}>Geometry Editor (Phase 3 Gate)</h2>
        <span className={draft.isConfirmed ? "badge" : "badge badge-warn"}>
          {draft.isConfirmed ? "Confirmed Geometry" : "Unconfirmed Draft"}
        </span>
      </div>

      <div style={{ display: "grid", gap: "0.65rem", fontSize: "0.85rem" }}>
        <label>
          Zone Name
          <input
            type="text"
            value={draft.zoneName}
            onChange={(e) => onChange({ ...draft, zoneName: e.target.value })}
            style={{ width: "100%", padding: "0.35rem", borderRadius: "6px", border: "1px solid var(--border-stone)" }}
          />
        </label>

        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.5rem" }}>
          <label>
            Width (_m)
            <input
              type="number"
              min={2}
              max={50}
              step={0.5}
              value={draft.width_m}
              onChange={(e) => onChange({ ...draft, width_m: Math.max(2, Number(e.target.value)) })}
              style={{ width: "100%", padding: "0.35rem", borderRadius: "6px", border: "1px solid var(--border-stone)" }}
            />
          </label>
          <label>
            Depth (_m)
            <input
              type="number"
              min={2}
              max={50}
              step={0.5}
              value={draft.depth_m}
              onChange={(e) => onChange({ ...draft, depth_m: Math.max(2, Number(e.target.value)) })}
              style={{ width: "100%", padding: "0.35rem", borderRadius: "6px", border: "1px solid var(--border-stone)" }}
            />
          </label>
        </div>

        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.5rem" }}>
          <label>
            Ceiling Height (_m)
            <input
              type="number"
              min={2.2}
              max={8}
              step={0.1}
              value={draft.ceiling_height_m}
              onChange={(e) => onChange({ ...draft, ceiling_height_m: Math.max(2.2, Number(e.target.value)) })}
              style={{ width: "100%", padding: "0.35rem", borderRadius: "6px", border: "1px solid var(--border-stone)" }}
            />
          </label>
          <label>
            WWR (_pct)
            <input
              type="number"
              min={0}
              max={90}
              step={5}
              value={draft.wwr_pct}
              onChange={(e) => onChange({ ...draft, wwr_pct: Math.min(90, Math.max(0, Number(e.target.value))) })}
              style={{ width: "100%", padding: "0.35rem", borderRadius: "6px", border: "1px solid var(--border-stone)" }}
            />
          </label>
        </div>

        <div style={{ color: "var(--ink-muted)" }}>
          Derived Geometry: {floorArea_m2.toFixed(1)} m2 · {volume_m3.toFixed(1)} m3
        </div>

        <label style={{ display: "flex", alignItems: "center", gap: "0.45rem", cursor: "pointer" }}>
          <input
            type="checkbox"
            checked={draft.isConfirmed}
            onChange={(e) => onChange({ ...draft, isConfirmed: e.target.checked })}
          />
          <span>Human-confirmed dimensions &amp; openings (required before simulation)</span>
        </label>
      </div>
    </section>
  );
}
