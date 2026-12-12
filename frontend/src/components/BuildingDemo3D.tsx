"use client";

interface BuildingDemo3DProps {
  coolRoofActive: boolean;
  shadingActive: boolean;
  ventilationActive: boolean;
  hasStoredRun: boolean;
}

export function BuildingDemo3D({
  coolRoofActive,
  shadingActive,
  ventilationActive,
  hasStoredRun,
}: BuildingDemo3DProps) {
  return (
    <div className="card">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.75rem" }}>
        <strong>Isometric Envelope Preview</strong>
        <span className={hasStoredRun ? "badge" : "badge badge-warn"}>
          {hasStoredRun
            ? "Backed by Stored Run"
            : "Illustrative Preview (Mock Data — Not a Stored Physics Run)"}
        </span>
      </div>

      <svg viewBox="0 0 360 220" width="100%" height="210" aria-label="Illustrative 3D building massing">
        {/* Ground shadow */}
        <polygon points="75,168 180,205 290,162 185,125" fill="#e4dac8" />
        {/* Left wall */}
        <polygon points="85,105 180,140 180,195 85,160" fill="#dfd5c3" stroke="#8e7f6b" strokeWidth="1.5" />
        {/* Right wall */}
        <polygon points="180,140 275,102 275,157 180,195" fill="#cfc2ad" stroke="#8e7f6b" strokeWidth="1.5" />
        {/* Roof */}
        <polygon
          points="85,105 180,68 275,102 180,140"
          fill={coolRoofActive ? "#fcfaf6" : "#b8ab97"}
          stroke="#6c6256"
          strokeWidth="1.5"
        />
        {/* Windows on right wall */}
        <polygon points="200,144 222,135 222,158 200,167" fill="#9fb6be" stroke="#6c6256" strokeWidth="1" />
        <polygon points="236,130 258,121 258,144 236,153" fill="#9fb6be" stroke="#6c6256" strokeWidth="1" />

        {/* Exterior shading louvers */}
        {shadingActive && (
          <>
            <line x1="198" y1="142" x2="224" y2="132" stroke="#b56547" strokeWidth="3" />
            <line x1="234" y1="128" x2="260" y2="118" stroke="#b56547" strokeWidth="3" />
          </>
        )}

        {/* Night-purge airflow arrows */}
        {ventilationActive && (
          <path
            d="M 55 135 Q 115 110 155 125"
            fill="none"
            stroke="#5c7662"
            strokeWidth="2.5"
            strokeDasharray="4 3"
          />
        )}
      </svg>

      <p style={{ margin: "0.5rem 0 0", fontSize: "0.85rem", color: "var(--ink-muted)" }}>
        Visual state only. No simulated temperatures or BDT savings are displayed without a stored physics run.
      </p>
    </div>
  );
}
