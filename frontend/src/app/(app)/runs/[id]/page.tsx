"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { BuildingViewer, HeatLegend } from "@/components/three/BuildingViewer";
import { ParetoChart } from "@/components/ParetoChart";
import { SeriesChart } from "@/components/SeriesChart";
import { Badge, ErrorState, Skeleton, Mono, Section, MetricTile, SectionDivider } from "@/components/ui/primitives";
import { api, useData, type Report, type Viz } from "@/lib/api";
import { bdt, FLAG_TEXT, modeLabel, num } from "@/lib/format";
import { defaultPackage, hottestHour, labelAt, tempRange } from "@/lib/runView";
import { modelFor, sunFor } from "@/lib/vizModel";

export default function RunPage() {
  const { id } = useParams<{ id: string }>();
  const report = useData(`run:${id}`, () => api.run(id));
  const viz = useData(`viz:${id}`, () => api.viz(id));
  const error = report.error ?? viz.error;
  return (
    <div className="py-8">
      <nav aria-label="Breadcrumb" className="font-mono text-xs text-ink-2">
        <Link href="/runs" className="underline">Runs</Link> / <span>{id}</span>
      </nav>
      {error ? <div className="mt-6"><ErrorState message={error} /></div>
        : report.data && viz.data ? <RunView report={report.data} viz={viz.data} />
        : <div className="mt-6"><Skeleton /></div>}
    </div>
  );
}

function RunView({ report, viz }: { report: Report; viz: Viz }) {
  const [selected, setSelected] = useState(() => defaultPackage(report));
  const [hour, setHour] = useState(() => hottestHour(viz, report.baseline_id));
  const pkg = report.packages.find((p) => p.id === selected)!;
  const base = report.packages.find((p) => p.id === report.baseline_id)!;
  const labels = Object.fromEntries(report.catalog.items.map((i) => [i.id, i.label]));
  const obj = report.objective;
  const change = base.objective ? ((pkg.objective - base.objective) / base.objective) * 100 : 0;
  const nHours = viz.series.t_out.length;
  const tIn = viz.series.zone_t[selected];
  const sorted = [...report.packages].sort((a, b) => a.cost_bdt.low + a.cost_bdt.high - b.cost_bdt.low - b.cost_bdt.high);

  return (
    <>
      <header className="mt-4 flex flex-col gap-3">
        <h1 className="font-display text-3xl font-semibold tracking-tight md:text-4xl">{report.name}</h1>
        <div className="flex flex-wrap gap-2">
          <Badge tone="steel">{modeLabel(report.mode)}</Badge>
          <Badge tone="warn">Scenario, not forecast</Badge>
          <Badge tone="warn">Synthetic climate</Badge>
          <Badge>{report.scenario.tag}</Badge>
        </div>
      </header>

      <aside aria-label="Flags" className="mt-6 border-l-4 border-partial bg-paper-2 p-4">
        <p className="font-mono text-xs uppercase tracking-widest text-partial">Read before using these numbers</p>
        <ul className="mt-2 space-y-1 text-sm">
          {report.flags.map((f) => (
            <li key={f}><Mono>{f}</Mono> · {FLAG_TEXT[f] ?? "See limitations."}</li>
          ))}
        </ul>
      </aside>

      <div className="mt-8 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <MetricTile label="Baseline" value={num(base.objective)} unit={obj.unit} note={obj.label} />
        <MetricTile label={`Package ${pkg.id}`} value={num(pkg.objective)} unit={obj.unit}
          note={pkg.uncertainty ? `P10–P90: ${num(pkg.uncertainty.p10)} – ${num(pkg.uncertainty.p90)} ${obj.unit} (n=${pkg.uncertainty.n})` : "No uncertainty run for this package"} />
        <MetricTile label="Change vs baseline" value={`${change > 0 ? "+" : ""}${num(change, 1)}`} unit="%"
          note={report.mode === "conditioned" ? `Peak cooling ${num(pkg.metrics.peak_cooling_kw, 1)} kW (sensible)` : `Hours above limit: ${num(pkg.metrics.overheating_hours)} of ${num(pkg.metrics.hours_total)}`} />
        <MetricTile label="Cost range" value={bdt(pkg.cost_bdt.low, pkg.cost_bdt.high)} note={<Badge tone="warn">Placeholder costs</Badge>} />
      </div>

      <Section eyebrow="Trade-off" title="Cost versus performance">
        <div className="grid gap-6 lg:grid-cols-[1.1fr_1fr]">
          <div>
            <ParetoChart report={report} selectedId={selected} onSelect={setSelected} />
          </div>
          <div className="flex flex-col gap-3">
            <BuildingViewer label={`Package ${pkg.id} of run ${report.run_id}`} models={[modelFor(viz, selected, hour)]} sun={sunFor(viz, hour)}
              legend={tIn && <HeatLegend range={tempRange(viz)} runId={report.run_id} value={tIn[hour]} />}
              caption={<>{viz.geometry.label} · run {report.run_id} · {pkg.id} · {labelAt(viz, hour)}</>} />
            <label className="flex flex-col gap-1 font-mono text-xs text-ink-2">
              Hour: {labelAt(viz, hour)} · outdoor {num(viz.series.t_out[hour], 1)} °C
              {tIn && <> · indoor ({pkg.id}) {num(tIn[hour], 1)} °C</>}
              <input type="range" min={0} max={nHours - 1} value={hour} onChange={(e) => setHour(Number(e.target.value))}
                className="accent-[var(--color-accent)]" aria-label="Hour of the simulated period" />
            </label>
            <div className="border border-concrete-200 p-3 text-sm">
              <p className="font-mono text-xs uppercase tracking-widest text-accent">Package {pkg.id}</p>
              <ul className="mt-1 list-inside list-disc">
                {pkg.interventions.length ? pkg.interventions.map((i) => <li key={i}>{labels[i] ?? i}</li>) : <li>No interventions (baseline)</li>}
              </ul>
            </div>
          </div>
        </div>
      </Section>

      <SectionDivider />

      <Section eyebrow="Hourly" title="Temperatures over the simulated period">
        <SeriesChart viz={viz} baselineId={report.baseline_id} selectedId={selected} hour={hour} onHour={setHour} />
        <p className="mt-2 text-xs text-ink-2">Click the chart or use the slider above to move the 3D view to that hour.</p>
      </Section>

      <Section eyebrow="All packages" title={`Every combination (${report.packages.length})`}>
        <div className="overflow-x-auto border border-concrete-200">
          <table className="w-full min-w-[720px] text-left text-sm">
            <thead className="bg-paper-2 font-mono text-[11px] uppercase text-ink-2">
              <tr>
                <th className="p-2">Package</th><th className="p-2">Interventions</th><th className="p-2">Cost (placeholder)</th>
                <th className="p-2">{obj.label} ({obj.unit})</th><th className="p-2">P10–P90</th>
              </tr>
            </thead>
            <tbody>
              {sorted.map((p) => (
                <tr key={p.id} className={`border-t border-concrete-200 ${p.id === selected ? "bg-accent-soft" : ""}`}>
                  <td className="p-2 font-mono">
                    {p.pareto ? (
                      <button className="underline" onClick={() => setSelected(p.id)} aria-pressed={p.id === selected}>{p.id}</button>
                    ) : p.id}
                    {p.pareto && <span className="ml-1 text-accent" title="On the Pareto front">■</span>}
                  </td>
                  <td className="p-2">{p.interventions.map((i) => labels[i] ?? i).join(", ") || "Baseline"}</td>
                  <td className="p-2 font-mono text-xs">{bdt(p.cost_bdt.low, p.cost_bdt.high)}</td>
                  <td className="p-2 font-mono">{num(p.objective)}</td>
                  <td className="p-2 font-mono text-xs">{p.uncertainty ? `${num(p.uncertainty.p10)} – ${num(p.uncertainty.p90)}` : "–"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-2 text-xs text-ink-2">Only Pareto packages (■) carry uncertainty runs and hourly series, so only they can be selected.</p>
      </Section>

      <Section eyebrow="Honesty" title="Assumptions, uncertainty and limitations">
        <div className="grid gap-6 md:grid-cols-3">
          <List title="Assumptions" items={report.assumptions} />
          <List title={`Uncertainty (${report.uncertainty_method.method}, n=${report.uncertainty_method.samples})`} items={report.uncertainty_method.inputs} mono />
          <List title="Limitations" items={report.limitations} />
        </div>
        <p className="mt-4 text-xs text-ink-2">
          Catalog: {report.catalog.provenance.status} · {report.catalog.provenance.source} ({report.catalog.provenance.date}, {report.catalog.provenance.region})
        </p>
      </Section>

      <section aria-label="Provenance" className="blueprint border border-concrete-200 p-4">
        <p className="font-mono text-xs uppercase tracking-widest text-accent">Provenance</p>
        <dl className="mt-2 grid gap-x-6 gap-y-1 font-mono text-xs md:grid-cols-[auto_1fr]">
          <dt className="text-concrete-600">run_id</dt><dd>{report.run_id}</dd>
          <dt className="text-concrete-600">input_sha256</dt><dd className="break-all">{report.input_sha256}</dd>
          <dt className="text-concrete-600">output_sha256</dt><dd className="break-all">{report.output_sha256}</dd>
          <dt className="text-concrete-600">engines</dt><dd>{Object.values(report.engine_versions).join(" · ")}</dd>
          <dt className="text-concrete-600">catalog</dt><dd>{report.catalog_version}</dd>
          <dt className="text-concrete-600">created_at</dt><dd>{report.created_at}</dd>
        </dl>
      </section>
    </>
  );
}

function List({ title, items, mono = false }: { title: string; items: string[]; mono?: boolean }) {
  return (
    <div>
      <h3 className="font-display font-semibold">{title}</h3>
      <ul className={`mt-2 list-inside list-disc space-y-1 text-sm text-ink-2 ${mono ? "font-mono text-xs" : ""}`}>
        {items.map((i) => <li key={i}>{i}</li>)}
      </ul>
    </div>
  );
}
