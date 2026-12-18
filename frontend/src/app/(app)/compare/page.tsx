"use client";
import Link from "next/link";
import { useState, type ReactNode } from "react";
import { surfaceLabel } from "@/components/findings/Findings";
import { BuildingViewer } from "@/components/three/BuildingViewer";
import { Badge, EmptyState, ErrorState, PageHeader, Skeleton } from "@/components/ui/primitives";
import { api, useData, type Package, type Report, type Viz } from "@/lib/api";
import { bdt, modeLabel, num } from "@/lib/format";
import { packageOption } from "@/lib/packages";
import { defaultPackage } from "@/lib/runView";
import { modelFor } from "@/lib/vizModel";

type Loaded = { report: Report; viz: Viz };

export default function ComparePage() {
  const runs = useData("runs", api.runs);
  const [chosen, setChosen] = useState<string[] | null>(null);
  const ids = chosen ?? (runs.data ?? []).slice(0, 2).map((r) => r.run_id);
  const data = useData(ids.length ? `cmp:${ids.join(",")}` : null, () =>
    Promise.all(ids.map((id) => Promise.all([api.run(id), api.viz(id)]).then(([report, viz]) => ({ report, viz })))));
  const [pkgs, setPkgs] = useState<Record<string, string>>({});
  const toggle = (id: string) => setChosen((c) => {
    const cur = c ?? ids;
    return cur.includes(id) ? cur.filter((x) => x !== id) : cur.length >= 4 ? cur : [...cur, id];
  });

  return (
    <div className="flex flex-col gap-5">
      <PageHeader eyebrow="Compare" title="Runs and packages side by side">
        Pick two to four stored runs and a package for each. Differences are shown against the first column.
      </PageHeader>
      {runs.error ? <ErrorState message={runs.error} /> : !runs.data ? <Skeleton className="h-24" /> : (
        <fieldset className="flex flex-wrap gap-2">
          <legend className="sr-only">Runs to compare</legend>
          {runs.data.map((r) => (
            <label key={r.run_id} className={`flex cursor-pointer items-center gap-2 border px-3 py-1.5 text-sm ${ids.includes(r.run_id) ? "border-accent bg-accent-soft" : "border-concrete-200"}`}>
              <input type="checkbox" checked={ids.includes(r.run_id)} onChange={() => toggle(r.run_id)} className="accent-[var(--color-accent)]" />
              {r.name}
            </label>
          ))}
        </fieldset>
      )}
      {ids.length < 2 ? <EmptyState title="Choose at least two runs" />
        : data.error ? <ErrorState message={data.error} />
        : !data.data ? <Skeleton className="h-96" label="Loading runs" />
        : <CompareBody loaded={data.data} pkgs={pkgs} setPkg={(run, p) => setPkgs((s) => ({ ...s, [run]: p }))} />}
    </div>
  );
}

function CompareBody({ loaded, pkgs, setPkg }: { loaded: Loaded[]; pkgs: Record<string, string>; setPkg: (run: string, p: string) => void }) {
  const cols = loaded.map(({ report, viz }) => {
    const pid = pkgs[report.run_id] ?? defaultPackage(report);
    return { report, viz, pkg: report.packages.find((p) => p.id === pid)!, base: report.packages.find((p) => p.id === report.baseline_id)! };
  });
  const ref = cols[0];
  const sameObjective = (c: typeof ref) => c.report.objective.key === ref.report.objective.key;
  const delta = (c: typeof ref, get: (p: Package) => number, lowerIsBetter = true): ReactNode => {
    if (c === ref || !sameObjective(c)) return null;
    const d = get(c.pkg) - get(ref.pkg);
    if (Math.abs(d) < 1e-9) return <span className="ml-1 font-mono text-[11px] text-ink-2">= same</span>;
    const better = lowerIsBetter ? d < 0 : d > 0;
    return <span className={`ml-1 font-mono text-[11px] ${better ? "text-passed" : "text-failed"}`}>{better ? "▼" : "▲"} {d > 0 ? "+" : ""}{num(d)}</span>;
  };
  const rows: [string, (c: typeof ref) => ReactNode][] = [
    ["Mode", (c) => modeLabel(c.report.mode)],
    ["Geometry", (c) => `${c.viz.geometry.floors} floors · ${c.viz.geometry.kind === "traced" ? "traced plan" : `${c.viz.geometry.engine_rectangle_m.join(" × ")} m`}`],
    ["Objective", (c) => `${c.report.objective.label} (${c.report.objective.unit})`],
    ["Baseline", (c) => num(c.base.objective)],
    ["Package result", (c) => <>{num(c.pkg.objective)}{delta(c, (p) => p.objective)}</>],
    ["Change vs own baseline", (c) => `${num(((c.pkg.objective - c.base.objective) / (c.base.objective || 1)) * 100, 1)} %`],
    ["P10–P90", (c) => (c.pkg.uncertainty ? `${num(c.pkg.uncertainty.p10)} – ${num(c.pkg.uncertainty.p90)}` : "–")],
    ["Cost min / likely / max", (c) => <>{bdt(c.pkg.cost_bdt.low, c.pkg.cost_bdt.high, c.pkg.cost_bdt.likely)}{delta(c, (p) => p.cost_bdt.likely)}</>],
    ["Problem hours", (c) => (c.pkg.heat_balance ? num(c.pkg.heat_balance.hours) : "not stored")],
    ["Top heat source", (c) => (c.pkg.heat_balance ? surfaceLabel(c.pkg.heat_balance.by_surface[0].id) : "not stored")],
    ["Recommended by the run", (c) => c.report.recommendation.package_id ?? "none"],
  ];

  return (
    <div className="flex flex-col gap-5">
      <BuildingViewer className="h-[46vh] min-h-[320px]" label="Compared buildings side by side, shared camera"
        models={cols.map((c) => modelFor(c.viz, c.pkg.id, null, `${c.report.run_id} · ${c.pkg.id}`))}
        caption={<>Shared camera. Geometry and interventions only; heat overlays are off because each run has its own stored series.</>} />
      <div className="overflow-x-auto border border-concrete-200">
        <table className="w-full text-left text-sm" style={{ minWidth: 220 + cols.length * 220 }}>
          <caption className="sr-only">Comparison of selected runs and packages</caption>
          <thead className="bg-paper-2 align-top">
            <tr>
              <th scope="col" className="px-3 py-2 font-mono text-[11px] font-normal uppercase text-ink-2">Field</th>
              {cols.map((c, i) => (
                <th key={c.report.run_id} scope="col" className="px-3 py-2 font-normal">
                  <Link href={`/runs/${c.report.run_id}`} className="font-medium underline">{c.report.name}</Link>
                  {i === 0 && <Badge tone="accent">reference</Badge>}
                  {i > 0 && !sameObjective(c) && <span className="block text-[11px] text-partial">different objective: no differences shown</span>}
                  <select value={c.pkg.id} onChange={(e) => setPkg(c.report.run_id, e.target.value)} aria-label={`Package for ${c.report.name}`}
                    className="mt-1 block w-full border border-concrete-400 bg-paper px-1 py-1 font-mono text-xs">
                    {c.report.packages.map((p) => <option key={p.id} value={p.id}>{packageOption(c.report, p)}</option>)}
                  </select>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map(([label, cell]) => (
              <tr key={label} className="border-t border-concrete-200">
                <th scope="row" className="px-3 py-2 text-left font-mono text-[11px] font-normal uppercase text-ink-2">{label}</th>
                {cols.map((c) => <td key={c.report.run_id} className="px-3 py-2 font-mono text-xs">{cell(c)}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="text-xs text-ink-2">▼ lower than the reference (better for cost and overheating), ▲ higher. All runs: synthetic climate, scenario_not_forecast.</p>
    </div>
  );
}
