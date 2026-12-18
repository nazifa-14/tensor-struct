"use client";
import Link from "next/link";
import { useState } from "react";
import { Table } from "@/components/ui/Table";
import { Badge, ButtonLink, EmptyState, ErrorState, PageHeader, Skeleton } from "@/components/ui/primitives";
import { api, DEMO_MODE, useData } from "@/lib/api";
import { modeLabel, num } from "@/lib/format";

export default function RunsPage() {
  const runs = useData("runs", api.runs);
  const [q, setQ] = useState("");
  const [mode, setMode] = useState("all");
  const [geometry, setGeometry] = useState("all");
  const rows = (runs.data ?? []).filter((r) =>
    (mode === "all" || r.mode === mode) && (geometry === "all" || r.geometry_kind === geometry) && r.name.toLowerCase().includes(q.trim().toLowerCase()));
  const select = "mt-1 border border-concrete-400 bg-paper px-2 py-1 text-sm text-ink";

  return (
    <div className="flex flex-col gap-5">
      <PageHeader eyebrow={DEMO_MODE ? "Demo mode · precomputed runs" : "Live"} title="Stored runs"
        actions={<ButtonLink href="/analyze" variant="primary" size="sm">New analysis</ButtonLink>}>
        Every run is immutable and identified by a hash of its inputs. All demo runs use a synthetic climate: scenario results, not forecasts.
      </PageHeader>
      <div className="flex flex-wrap gap-3">
        <label className="flex flex-col font-mono text-xs text-ink-2">Search
          <input value={q} onChange={(e) => setQ(e.target.value)} className={select} placeholder="Run name" />
        </label>
        <label className="flex flex-col font-mono text-xs text-ink-2">Mode
          <select value={mode} onChange={(e) => setMode(e.target.value)} className={select}>
            <option value="all">All</option><option value="free_running">Free-running</option><option value="conditioned">Air-conditioned</option>
          </select>
        </label>
        <label className="flex flex-col font-mono text-xs text-ink-2">Geometry
          <select value={geometry} onChange={(e) => setGeometry(e.target.value)} className={select}>
            <option value="all">All</option><option value="traced">Traced plan</option><option value="rectangle">Rectangle inputs</option>
          </select>
        </label>
      </div>
      {runs.error ? <ErrorState message={runs.error} /> : !runs.data ? <Skeleton /> : runs.data.length === 0 ? (
        <EmptyState title="No stored runs yet" action={<ButtonLink href="/analyze" variant="primary">Start an analysis</ButtonLink>} />
      ) : rows.length === 0 ? <EmptyState title="No runs match these filters" /> : (
        <Table minWidth={1080} rows={rows} rowKey={(r) => r.run_id} caption="Stored runs" columns={[
          { key: "name", header: "Run", cell: (r) => <Link className="font-medium underline" href={`/runs/${r.run_id}`}>{r.name}</Link> },
          { key: "status", header: "Status", cell: () => <Badge tone="passed">■ stored</Badge> },
          { key: "mode", header: "Mode", cell: (r) => modeLabel(r.mode) },
          { key: "geo", header: "Geometry", cell: (r) => (r.geometry_kind === "traced" ? "Traced plan" : "Rectangle") },
          { key: "type", header: "Type", cell: (r) => r.building_type },
          { key: "obj", header: "Baseline → best on front", mono: true, cell: (r) => `${num(r.baseline_objective)} → ${num(r.best_pareto_objective)} ${r.objective.unit}` },
          { key: "rec", header: "Recommended", mono: true, cell: (r) => r.recommended_id ?? "–" },
          { key: "q", header: "Inputs", cell: (r) => <Badge tone={r.input_quality === "high" ? "passed" : r.input_quality === "medium" ? "partial" : "failed"}>{r.input_quality}</Badge> },
          { key: "n", header: "Pareto / all", mono: true, cell: (r) => `${r.n_pareto} / ${r.n_packages}` },
          { key: "id", header: "run_id", mono: true, cell: (r) => r.run_id },
        ]} />
      )}
    </div>
  );
}
