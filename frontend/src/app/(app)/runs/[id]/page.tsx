"use client";
import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { useState } from "react";
import { AssistantPanel } from "@/components/findings/AssistantPanel";
import { Caveats, ClimateCard, EngineRecommendation, HeatBalanceChart, InputQuality, ProblemSurfaces, SensitivityChart, WhatIfBudget } from "@/components/findings/Findings";
import { Provenance } from "@/components/findings/Provenance";
import { ParetoChart } from "@/components/ParetoChart";
import { SeriesChart } from "@/components/SeriesChart";
import { BuildingViewer, HeatLegend } from "@/components/three/BuildingViewer";
import { Tabs } from "@/components/ui/interactive";
import { Badge, Card, ErrorState, MetricTile, Mono, Skeleton } from "@/components/ui/primitives";
import { api, useData, type Report, type Viz } from "@/lib/api";
import { bdt, FLAG_TEXT, modeLabel, num } from "@/lib/format";
import { defaultPackage, hottestHour, labelAt, tempRange } from "@/lib/runView";
import { modelFor, sunFor } from "@/lib/vizModel";

export default function RunPage() {
  const { id } = useParams<{ id: string }>();
  const params = useSearchParams();
  const budgetParam = Number(params.get("budget"));
  const replay = params.get("replay");
  const report = useData(`run:${id}`, () => api.run(id));
  const viz = useData(`viz:${id}`, () => api.viz(id));
  const error = report.error ?? viz.error;
  return (
    <div>
      <nav aria-label="Breadcrumb" className="font-mono text-xs text-ink-2">
        <Link href="/runs" className="underline">Runs</Link> / <span>Run {id}</span> / <span>Findings</span>
      </nav>
      {replay && (
        <p role="note" className="mt-3 border-l-4 border-steel bg-paper-2 p-3 text-sm">
          <strong>Demo mode: precomputed.</strong>{" "}
          {replay === "exact"
            ? "This stored run used exactly the inputs you confirmed; it was replayed, not recomputed."
            : "Your traced building was not simulated (no backend in demo mode). This is the precomputed sample run, shown so you can explore the findings screen."}
        </p>
      )}
      {error ? <div className="mt-6"><ErrorState message={error} /></div>
        : report.data && viz.data ? <Findings report={report.data} viz={viz.data} initialBudget={budgetParam > 0 ? budgetParam : null} />
        : <div className="mt-6 grid gap-6 lg:grid-cols-[3fr_2fr]"><Skeleton className="h-[520px]" /><Skeleton className="h-[520px]" label="Loading findings" /></div>}
    </div>
  );
}

function InterventionToggles({ report, current, onPick }: { report: Report; current: string[]; onPick: (id: string) => void }) {
  const items = report.catalog.items;
  const toggle = (id: string) => {
    const want = new Set(current.includes(id) ? current.filter((c) => c !== id) : [...current, id]);
    const match = report.packages.find((p) => p.interventions.length === want.size && p.interventions.every((i) => want.has(i)));
    if (match) onPick(match.id);
  };
  const blockedBy = (id: string) => items.find((o) => current.includes(o.id) && (o.excludes.includes(id) || items.find((x) => x.id === id)?.excludes.includes(o.id)));
  return (
    <fieldset className="flex flex-wrap gap-2">
      <legend className="mb-1 font-mono text-[10px] uppercase tracking-widest text-concrete-600">Interventions in the shown package</legend>
      {items.map((it) => {
        const blocker = current.includes(it.id) ? undefined : blockedBy(it.id);
        return (
          <label key={it.id} title={blocker ? `Not combined with ${blocker.label}` : undefined}
            className={`flex items-center gap-1.5 border px-2 py-1 text-xs ${blocker ? "cursor-not-allowed opacity-50" : "cursor-pointer"} ${current.includes(it.id) ? "border-accent bg-accent-soft" : "border-concrete-200"}`}>
            <input type="checkbox" checked={current.includes(it.id)} disabled={Boolean(blocker)} onChange={() => toggle(it.id)} className="accent-[var(--color-accent)]" />
            {it.label}
          </label>
        );
      })}
    </fieldset>
  );
}

function Findings({ report, viz, initialBudget }: { report: Report; viz: Viz; initialBudget: number | null }) {
  const [selected, setSelected] = useState(() => defaultPackage(report));
  const [hour, setHour] = useState(() => hottestHour(viz, report.baseline_id));
  const [view, setView] = useState<"single" | "split">("single");
  const [showDominated, setShowDominated] = useState(true);
  const [budget, setBudget] = useState<number | null>(initialBudget ?? report.recommendation.budget_bdt);
  const pkg = report.packages.find((p) => p.id === selected)!;
  const base = report.packages.find((p) => p.id === report.baseline_id)!;
  const obj = report.objective;
  const change = base.objective ? ((pkg.objective - base.objective) / base.objective) * 100 : 0;
  const t = viz.series.zone_t[selected];
  const range = tempRange(viz);
  const models = view === "split" && selected !== base.id
    ? [modelFor(viz, base.id, hour, `Before · ${base.id}`), modelFor(viz, selected, hour, `After · ${selected}`)]
    : [modelFor(viz, selected, hour)];
  const ach = viz.series.ach[selected]?.[hour];
  const achBase = Math.min(...(viz.series.ach[selected] ?? [0]));

  return (
    <div className="mt-3 grid gap-6 lg:grid-cols-[3fr_2fr]">
      {/* left: the building */}
      <div className="flex flex-col gap-3 lg:sticky lg:top-20 lg:self-start">
        <BuildingViewer className="h-[52vh] min-h-[340px] lg:h-[min(60vh,600px)]" label={`Package ${pkg.id} of run ${report.run_id}`}
          models={models} sun={sunFor(viz, hour)}
          legend={t && <HeatLegend range={range} runId={report.run_id} value={t[hour]}
            extra={<>
              <div className="text-ink-2">wind {num(viz.series.wind_speed[hour], 1)} m/s from {num(viz.series.wind_dir[hour])}° · RH {num(viz.series.rh[hour])}%</div>
              {ach !== undefined && ach > achBase + 0.05 && <div className="text-ink-2">air exchange {num(ach, 1)} ACH · direction not modelled</div>}
            </>} />}
          caption={<>{viz.geometry.label} · run {report.run_id} · {view === "split" ? `${base.id} vs ${pkg.id}` : pkg.id} · {labelAt(viz, hour)} · scenario_not_forecast</>} />
        <div className="flex flex-col gap-3 border border-concrete-200 p-3">
          <label className="flex flex-col gap-1 font-mono text-xs text-ink-2">
            <span>{labelAt(viz, hour)} · outdoor {num(viz.series.t_out[hour], 1)} °C · indoor {pkg.id} {t ? `${num(t[hour], 1)} °C (simulated)` : "series not stored"}
              {viz.series.comfort_upper && <> · limit {num(viz.series.comfort_upper[hour], 1)} °C</>}</span>
            <input type="range" min={0} max={viz.series.hours - 1} value={hour} onChange={(e) => setHour(Number(e.target.value))}
              className="accent-[var(--color-accent)]" aria-label="Hour within the stored hottest two-week window" />
          </label>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <Tabs label="View mode" value={view} onChange={setView} tabs={[{ id: "single", label: "Single" }, { id: "split", label: "Before / after" }]} />
            <span className="font-mono text-[11px] text-ink-2">Hourly data: hottest {Math.round(viz.series.hours / 24)} days of {viz.daily.days}</span>
          </div>
          <InterventionToggles report={report} current={pkg.interventions} onPick={setSelected} />
          {!t && <p className="text-xs text-partial">No hourly series is stored for {pkg.id}, so the 3D view shows its geometry without the heat overlay. {report.detail_basis}</p>}
        </div>
      </div>

      {/* right: findings */}
      <div className="flex min-w-0 flex-col gap-6">
        <header className="flex flex-col gap-2">
          <h1 className="font-display text-2xl font-semibold tracking-tight">{report.name}</h1>
          <div className="flex flex-wrap gap-2">
            <Badge tone="steel">{modeLabel(report.mode)}</Badge>
            <Badge tone="warn">scenario_not_forecast</Badge>
            <Badge tone="warn">Synthetic climate</Badge>
            <Badge>{viz.geometry.label}</Badge>
            <Badge>{report.building_type}</Badge>
            {report.climate.heatwave_days.length > 0 && <Badge tone="failed">Heatwave stress test</Badge>}
          </div>
        </header>

        <aside aria-label="Flags" className="border-l-4 border-partial bg-paper-2 p-3">
          <p className="font-mono text-[11px] uppercase tracking-widest text-partial">Read before using these numbers</p>
          <ul className="mt-1 space-y-1 text-sm">
            {report.flags.map((f) => <li key={f}><Mono className="text-[11px]">{f}</Mono> · {FLAG_TEXT[f] ?? "See limitations."}</li>)}
          </ul>
        </aside>

        <section aria-label="Summary" className="grid grid-cols-2 gap-3">
          <MetricTile label={`Baseline ${base.id}`} value={num(base.objective)} unit={obj.unit} note={obj.label} />
          <MetricTile label={`Package ${pkg.id}`} value={num(pkg.objective)} unit={obj.unit}
            note={pkg.uncertainty ? `P10–P90 ${num(pkg.uncertainty.p10)}–${num(pkg.uncertainty.p90)} (n=${pkg.uncertainty.n})` : "Uncertainty run for Pareto packages only"} />
          <MetricTile label="Change" value={`${change > 0 ? "+" : ""}${num(change, 1)}`} unit="%"
            note={report.mode === "conditioned" ? `Peak sensible cooling ${num(pkg.metrics.peak_cooling_kw, 1)} kW` : `Hours above limit ${num(pkg.metrics.overheating_hours)} of ${num(pkg.metrics.hours_total)}`} />
          <MetricTile label="Cost min / likely / max" value={<span className="text-base">{bdt(pkg.cost_bdt.low, pkg.cost_bdt.high, pkg.cost_bdt.likely)}</span>}
            source={`${report.catalog.provenance.status} · ${report.catalog.provenance.date}`} />
        </section>

        <Card eyebrow="Recommendation" title="What to do first">
          <EngineRecommendation report={report} selected={selected} onSelect={setSelected} />
        </Card>

        <div id="assistant" className="scroll-mt-24">
          <Card eyebrow="Ask" title="Engineering assistant">
            <AssistantPanel runId={report.run_id} />
          </Card>
        </div>

        <Card eyebrow="Where heat comes from" title="Problem surfaces">
          <ProblemSurfaces base={base} pkg={pkg} detailBasis={report.detail_basis} />
          <p className="mt-2 text-xs text-ink-2">Single-zone model: surfaces are ranked, not rooms.</p>
        </Card>

        <Card eyebrow="Energy balance" title="Heat-gain breakdown">
          <HeatBalanceChart base={base} pkg={pkg} basis={report.heat_balance_basis} detailBasis={report.detail_basis} />
        </Card>

        <Card eyebrow="What if" title="Other budgets"
          actions={<label className="flex items-center gap-1 font-mono text-[11px]">Budget
            <input type="number" min={0} step={10000} value={budget ?? ""} placeholder="none" onChange={(e) => setBudget(e.target.value ? Number(e.target.value) : null)}
              className="w-24 border border-concrete-400 bg-paper px-1 py-0.5" aria-label="Budget in BDT (likely cost)" /></label>}>
          <WhatIfBudget report={report} budget={budget} selected={selected} onSelect={setSelected} />
          <p className="mt-2 text-xs text-ink-2">Type a budget to see alternatives, ranked by reduction per lakh BDT of likely (placeholder) cost.</p>
        </Card>

        <Card eyebrow="Trade-off" title="Cost versus performance"
          actions={<label className="flex items-center gap-1 text-xs"><input type="checkbox" checked={showDominated} onChange={(e) => setShowDominated(e.target.checked)} /> dominated</label>}>
          <ParetoChart report={report} selectedId={selected} onSelect={setSelected} showDominated={showDominated} budget={budget} />
        </Card>

        <Card eyebrow="Uncertainty" title="What moves the result most">
          <SensitivityChart report={report} />
          <p className="mt-3 text-xs text-ink-2">P10/P50/P90 bands: {report.uncertainty_method.method}, n={report.uncertainty_method.samples}; inputs {report.uncertainty_method.inputs.join("; ")}.</p>
        </Card>

        <Card eyebrow="Context" title="Practical caveats">
          <Caveats report={report} />
        </Card>

        <Card eyebrow="Inputs" title="How much of this is measured?">
          <InputQuality report={report} />
        </Card>

        <Card eyebrow="Climate" title="Outdoor conditions">
          <ClimateCard report={report} />
        </Card>

        <Card eyebrow="Hourly" title="Temperatures, hottest two weeks">
          <SeriesChart viz={viz} baselineId={base.id} selectedId={selected} hour={hour} onHour={setHour} />
        </Card>

        <Card eyebrow="Honesty" title="Assumptions and limitations">
          <h3 className="font-display text-sm font-semibold">Assumptions</h3>
          <ul className="mt-1 list-inside list-disc space-y-0.5 text-sm text-ink-2">{report.assumptions.map((a) => <li key={a}>{a}</li>)}</ul>
          <h3 className="mt-3 font-display text-sm font-semibold">Limitations</h3>
          <ul className="mt-1 list-inside list-disc space-y-0.5 text-sm text-ink-2">{report.limitations.map((a) => <li key={a}>{a}</li>)}</ul>
        </Card>

        <Provenance report={report} />
      </div>
    </div>
  );
}
