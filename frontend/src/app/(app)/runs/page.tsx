"use client";
import Link from "next/link";
import { useState } from "react";
import { ErrorState, Skeleton, Section } from "@/components/ui/primitives";
import { api, DEMO_MODE, useData } from "@/lib/api";
import { modeLabel, num } from "@/lib/format";

export default function RunsPage() {
  const runs = useData("runs", api.runs);
  const [q, setQ] = useState("");
  const [mode, setMode] = useState("all");
  const rows = (runs.data ?? []).filter(
    (r) => (mode === "all" || r.mode === mode) && r.name.toLowerCase().includes(q.trim().toLowerCase()),
  );

  return (
    <Section eyebrow={DEMO_MODE ? "Demo mode · precomputed runs" : "Live"} title="Stored runs">
      <div className="mb-4 flex flex-wrap gap-3">
        <label className="flex flex-col font-mono text-xs text-ink-2">
          Search
          <input value={q} onChange={(e) => setQ(e.target.value)} className="mt-1 border border-concrete-400 bg-paper px-2 py-1 text-sm text-ink" />
        </label>
        <label className="flex flex-col font-mono text-xs text-ink-2">
          Mode
          <select value={mode} onChange={(e) => setMode(e.target.value)} className="mt-1 border border-concrete-400 bg-paper px-2 py-1 text-sm text-ink">
            <option value="all">All</option>
            <option value="free_running">Free-running</option>
            <option value="conditioned">Air-conditioned</option>
          </select>
        </label>
      </div>
      {runs.error ? <ErrorState message={runs.error} /> : !runs.data ? <Skeleton /> : (
        <div className="overflow-x-auto border border-concrete-200">
          <table className="w-full min-w-[760px] text-left text-sm">
            <thead className="bg-paper-2 font-mono text-[11px] uppercase text-ink-2">
              <tr>
                <th className="p-2">Run</th><th className="p-2">Mode</th><th className="p-2">Objective</th>
                <th className="p-2">Baseline → best on front</th><th className="p-2">Pareto / packages</th><th className="p-2">run_id</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.run_id} className="border-t border-concrete-200 hover:bg-paper-2">
                  <td className="p-2"><Link className="font-medium underline" href={`/runs/${r.run_id}`}>{r.name}</Link></td>
                  <td className="p-2">{modeLabel(r.mode)}</td>
                  <td className="p-2 text-xs">{r.objective.label}</td>
                  <td className="p-2 font-mono text-xs">{num(r.baseline_objective)} → {num(r.best_pareto_objective)} {r.objective.unit}</td>
                  <td className="p-2 font-mono text-xs">{r.n_pareto} / {r.n_packages}</td>
                  <td className="p-2 font-mono text-xs">{r.run_id}</td>
                </tr>
              ))}
              {rows.length === 0 && <tr><td colSpan={6} className="p-4 text-center text-ink-2">No runs match.</td></tr>}
            </tbody>
          </table>
        </div>
      )}
      <p className="mt-3 text-xs text-ink-2">All runs use a synthetic hot-season climate. Scenario results, not forecasts.</p>
    </Section>
  );
}
