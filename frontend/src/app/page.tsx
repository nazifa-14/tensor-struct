"use client";

import { useEffect, useState } from "react";
import { BuildingDemo3D } from "@/components/BuildingDemo3D";
import { GeometryDraftState, GeometryEditor } from "@/components/GeometryEditor";
import { ILLUSTRATIVE_PARETO_OPTIONS } from "@/data/mockRuns";

interface StoredRun {
  run_id: string;
  run_kind: string;
  input_sha256: string;
  output_sha256?: string;
  catalog_version?: string;
  scenario_tag: string;
  status: string;
  created_at: string;
  result_json?: Record<string, unknown>;
}

export default function HomePage() {
  const [budgetTier, setBudgetTier] = useState<number>(60000);
  const [robustMode, setRobustMode] = useState<"worst_case" | "percentile" | "regret_spread">("worst_case");
  const [scenarioDeltaK, setScenarioDeltaK] = useState<number>(2.0);
  const [selectedMockId, setSelectedMockId] = useState<string>("mock-bundle");
  const [storedRuns, setStoredRuns] = useState<StoredRun[]>([]);
  const [selectedRunId, setSelectedRunId] = useState<string>("");
  const [gates, setGates] = useState<Record<string, { name: string; status: string; detail: string }>>({
    G1: { name: "Thermal Physics & BESTEST", status: "unverified", detail: "Backend offline" },
    G2: { name: "Budget-Aware Optimization", status: "unverified", detail: "Backend offline" },
    G3: { name: "Surrogate Physics Gate", status: "unverified", detail: "Backend offline" },
    G4: { name: "Agent Numeric Guard", status: "unverified", detail: "Backend offline" },
  });
  const [apiStatus, setApiStatus] = useState<string>("Illustrative mock-data mode");
  const [geometryDraft, setGeometryDraft] = useState<GeometryDraftState>({
    zoneName: "Dhaka Walkup Living Zone",
    width_m: 10,
    depth_m: 8,
    ceiling_height_m: 3.0,
    wwr_pct: 25,
    isConfirmed: false,
  });

  useEffect(() => {
    const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
    fetch(`${apiUrl}/api/v1/runs?limit=10`)
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error("API unavailable"))))
      .then((rows: StoredRun[]) => {
        if (Array.isArray(rows) && rows.length > 0) {
          setStoredRuns(rows);
          setSelectedRunId(rows[0].run_id);
          setApiStatus(`Connected: ${rows.length} stored run(s)`);
        }
      })
      .catch(() => {
        setApiStatus("Illustrative mock-data mode (start FastAPI run store for persisted outputs)");
      });
    fetch(`${apiUrl}/api/v1/gates`)
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (data && data.gates) {
          setGates(data.gates);
        }
      })
      .catch(() => {});
  }, []);

  const selectedOption =
    ILLUSTRATIVE_PARETO_OPTIONS.find((o) => o.id === selectedMockId) ?? ILLUSTRATIVE_PARETO_OPTIONS[0];
  const selectedRun = storedRuns.find((r) => r.run_id === selectedRunId) ?? null;

  const buildReportPayload = () => ({
    exported_at: new Date().toISOString(),
    mode: selectedRun ? "stored_run" : "illustrative_mock_only",
    scenario_tag: "scenario_not_forecast",
    controls: { budget_bdt: budgetTier, robust_mode: robustMode, scenario_delta_k_delta: scenarioDeltaK },
    geometry_draft: geometryDraft,
    selected_illustrative_option: selectedRun ? null : selectedOption,
    stored_run: selectedRun,
    assumptions: ["Explicit v2 units (_degc, _k_delta, _bdt)", "Passive interventions evaluated via RC physics"],
    limitations: ["Latent cooling/dehumidification not modeled", "Mock landing preview contains no physics numbers"],
    uncertainty: { confidence_score: selectedRun ? 0.8 : 0.0, note: "Illustrative mode has no calibrated confidence" },
  });

  const handleExportJson = () => {
    const blob = new Blob([JSON.stringify(buildReportPayload(), null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "tensor-struct-report.json";
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleExportHtml = () => {
    const payload = buildReportPayload();
    const html = `<!doctype html><html><head><meta charset="utf-8"><title>tensor-struct Engineering Report</title></head>
<body style="font-family:system-ui,sans-serif;max-width:820px;margin:2rem auto;background:#f7f3eb;color:#2e2923;padding:1.5rem">
<h1>tensor-struct Engineering Report</h1>
<p><strong>Mode:</strong> ${payload.mode} | <strong>Tag:</strong> ${payload.scenario_tag}</p>
<p><strong>Geometry:</strong> ${geometryDraft.zoneName} (${geometryDraft.width_m}m x ${geometryDraft.depth_m}m x ${geometryDraft.ceiling_height_m}m, WWR ${geometryDraft.wwr_pct}%, Confirmed: ${geometryDraft.isConfirmed})</p>
${selectedRun ? `<p><strong>Run ID:</strong> ${selectedRun.run_id} | <strong>Input SHA256:</strong> ${selectedRun.input_sha256}</p>` : "<p><em>No stored run selected; illustrative preview only.</em></p>"}
<h2>Assumptions &amp; Limitations</h2>
<ul>${payload.assumptions.map((a) => `<li>${a}</li>`).join("")}${payload.limitations.map((l) => `<li>${l}</li>`).join("")}</ul>
<pre>${JSON.stringify(payload, null, 2)}</pre>
</body></html>`;
    const blob = new Blob([html], { type: "text/html" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "tensor-struct-report.html";
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <main className="container">
      <header style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: "1.5rem", flexWrap: "wrap", gap: "1rem" }}>
        <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
          <svg width="32" height="32" viewBox="0 0 32 32" aria-hidden="true">
            <path d="M16 3 C16 3 7 14 7 20 a9 9 0 0 0 18 0 C25 14 16 3 16 3 Z" fill="#8e7f6b" opacity="0.85" />
            <circle cx="13" cy="20" r="2.2" fill="#f7f3eb" opacity="0.65" />
          </svg>
          <div>
            <h1 style={{ margin: 0, fontSize: "1.5rem" }}>tensor-struct</h1>
            <span style={{ fontSize: "0.85rem", color: "var(--ink-muted)" }}>
              Climate-Adaptive Building Intelligence · {apiStatus}
            </span>
          </div>
        </div>
        <div style={{ display: "flex", gap: "0.5rem" }}>
          <button className="btn btn-secondary" onClick={handleExportHtml}>
            Export HTML Report
          </button>
          <button className="btn" onClick={handleExportJson}>
            Export JSON Report
          </button>
        </div>
      </header>

      <div className="grid-2" style={{ marginBottom: "1.25rem" }}>
        <section className="card">
          <h2 style={{ marginTop: 0, fontSize: "1.05rem" }}>Stored Runs &amp; Scenario Controls</h2>
          <div style={{ display: "grid", gap: "0.85rem" }}>
            {storedRuns.length > 0 && (
              <label>
                <div style={{ fontSize: "0.85rem", marginBottom: "0.25rem" }}>Select Stored Run (/api/v1/runs)</div>
                <select
                  value={selectedRunId}
                  onChange={(e) => setSelectedRunId(e.target.value)}
                  style={{ width: "100%", padding: "0.45rem", borderRadius: "8px", border: "1px solid var(--border-stone)" }}
                >
                  {storedRuns.map((r) => (
                    <option key={r.run_id} value={r.run_id}>
                      {r.run_kind} · {r.run_id.slice(0, 8)} ({r.status})
                    </option>
                  ))}
                </select>
              </label>
            )}

            <label>
              <div style={{ fontSize: "0.85rem", marginBottom: "0.25rem" }}>
                Budget Cap: <strong>{budgetTier.toLocaleString()} BDT</strong>
              </div>
              <input type="range" min={20000} max={200000} step={5000} value={budgetTier} onChange={(e) => setBudgetTier(Number(e.target.value))} style={{ width: "100%" }} />
            </label>

            <label>
              <div style={{ fontSize: "0.85rem", marginBottom: "0.25rem" }}>Robust Optimization Mode</div>
              <select
                value={robustMode}
                onChange={(e) => setRobustMode(e.target.value as typeof robustMode)}
                style={{ width: "100%", padding: "0.45rem", borderRadius: "8px", border: "1px solid var(--border-stone)" }}
              >
                <option value="worst_case">Worst Case</option>
                <option value="percentile">P90 Percentile</option>
                <option value="regret_spread">Regret / Spread</option>
              </select>
            </label>

            <label>
              <div style={{ fontSize: "0.85rem", marginBottom: "0.25rem" }}>
                Scenario Heatwave Delta (scenario_not_forecast): <strong>+{scenarioDeltaK.toFixed(1)} K</strong>
              </div>
              <input type="range" min={0} max={4} step={0.5} value={scenarioDeltaK} onChange={(e) => setScenarioDeltaK(Number(e.target.value))} style={{ width: "100%" }} />
            </label>

            <div>
              <div style={{ fontSize: "0.85rem", marginBottom: "0.4rem" }}>Illustrative Pareto Bundles</div>
              <div style={{ display: "grid", gap: "0.4rem" }}>
                {ILLUSTRATIVE_PARETO_OPTIONS.map((opt) => (
                  <button
                    key={opt.id}
                    type="button"
                    className={opt.id === selectedMockId ? "btn" : "btn btn-secondary"}
                    onClick={() => setSelectedMockId(opt.id)}
                    style={{ textAlign: "left" }}
                  >
                    {opt.label} · Cost: {opt.costTier} · Cooling: {opt.coolingTier}
                  </button>
                ))}
              </div>
            </div>
          </div>
        </section>

        <BuildingDemo3D
          coolRoofActive={selectedOption.interventions.includes("cool-roof-elastomeric-coat")}
          shadingActive={selectedOption.interventions.includes("exterior-bamboo-louver-shading")}
          ventilationActive={selectedOption.id !== "mock-baseline"}
          hasStoredRun={selectedRun !== null}
        />
      </div>

      <GeometryEditor draft={geometryDraft} onChange={setGeometryDraft} />

      <section className="card" style={{ marginTop: "1.25rem" }}>
        <h2 style={{ marginTop: 0, fontSize: "1.05rem" }}>Validation Gates (G1–G4)</h2>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: "0.75rem" }}>
          {Object.entries(gates).map(([gid, g]) => (
            <div key={gid} style={{ padding: "0.65rem", borderRadius: "8px", background: "var(--surface-sand)", border: "1px solid var(--border-stone)" }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <strong>{gid}</strong>
                <span className={g.status === "passed" ? "badge" : "badge badge-warn"}>{g.status}</span>
              </div>
              <div style={{ fontSize: "0.82rem", marginTop: "0.3rem" }}>{g.name}</div>
              <div style={{ fontSize: "0.75rem", color: "var(--ink-muted)", marginTop: "0.2rem" }}>{g.detail}</div>
            </div>
          ))}
        </div>
      </section>
    </main>
  );
}
