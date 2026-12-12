"use client";

import { useEffect, useState } from "react";
import { BuildingDemo3D } from "@/components/BuildingDemo3D";
import { ILLUSTRATIVE_PARETO_OPTIONS } from "@/data/mockRuns";

interface StoredRun {
  run_id: string;
  run_kind: string;
  input_sha256: string;
  scenario_tag: string;
  status: string;
  created_at: string;
}

export default function HomePage() {
  const [budgetTier, setBudgetTier] = useState<number>(60000);
  const [robustMode, setRobustMode] = useState<"worst_case" | "percentile" | "regret_spread">("worst_case");
  const [scenarioDeltaK, setScenarioDeltaK] = useState<number>(2.0);
  const [selectedMockId, setSelectedMockId] = useState<string>("mock-bundle");
  const [storedRuns, setStoredRuns] = useState<StoredRun[]>([]);
  const [apiStatus, setApiStatus] = useState<string>("Mock-data mode (backend offline or no stored runs)");

  useEffect(() => {
    const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
    fetch(`${apiUrl}/api/v1/runs?limit=5`)
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error("API unavailable"))))
      .then((rows: StoredRun[]) => {
        if (Array.isArray(rows) && rows.length > 0) {
          setStoredRuns(rows);
          setApiStatus(`Connected: ${rows.length} stored run(s)`);
        }
      })
      .catch(() => {
        setApiStatus("Illustrative mock-data mode (start FastAPI run store for persisted outputs)");
      });
  }, []);

  const selectedOption =
    ILLUSTRATIVE_PARETO_OPTIONS.find((o) => o.id === selectedMockId) ?? ILLUSTRATIVE_PARETO_OPTIONS[0];

  const handleExportReport = () => {
    const report = {
      exported_at: new Date().toISOString(),
      mode: storedRuns.length > 0 ? "stored_runs_present" : "illustrative_mock_only",
      scenario_tag: "scenario_not_forecast",
      controls: { budget_bdt: budgetTier, robust_mode: robustMode, scenario_delta_k_delta: scenarioDeltaK },
      selected_illustrative_option: selectedOption,
      stored_runs: storedRuns,
    };
    const blob = new Blob([JSON.stringify(report, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "tensor-struct-report.json";
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <main className="container">
      <header style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: "1.5rem", flexWrap: "wrap", gap: "1rem" }}>
        <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
          {/* Subtle cement-droplet motif */}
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
        <button className="btn" onClick={handleExportReport}>
          Export JSON Report
        </button>
      </header>

      <div className="grid-2">
        <section className="card">
          <h2 style={{ marginTop: 0, fontSize: "1.1rem" }}>Scenario &amp; Pareto Controls</h2>
          <div style={{ display: "grid", gap: "0.9rem" }}>
            <label>
              <div style={{ fontSize: "0.85rem", marginBottom: "0.25rem" }}>
                Budget Cap: <strong>{budgetTier.toLocaleString()} BDT</strong>
              </div>
              <input
                type="range"
                min={20000}
                max={200000}
                step={5000}
                value={budgetTier}
                onChange={(e) => setBudgetTier(Number(e.target.value))}
                style={{ width: "100%" }}
              />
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
              <input
                type="range"
                min={0}
                max={4}
                step={0.5}
                value={scenarioDeltaK}
                onChange={(e) => setScenarioDeltaK(Number(e.target.value))}
                style={{ width: "100%" }}
              />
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
          hasStoredRun={storedRuns.length > 0}
        />
      </div>
    </main>
  );
}
