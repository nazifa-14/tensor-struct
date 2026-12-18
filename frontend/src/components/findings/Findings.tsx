"use client";
import type { Package, Report } from "@/lib/api";
import { bdt, num } from "@/lib/format";
import { labelsOf } from "@/lib/packages";
import { Badge, Button } from "@/components/ui/primitives";

const GROUPS = [
  { id: "roof", label: "Roof", fill: "hatch-concrete bg-concrete-200" },
  { id: "walls", label: "Walls", fill: "bg-concrete-400" },
  { id: "windows", label: "Windows", fill: "hatch-glazing bg-[#cfdbe3]" },
  { id: "ventilation", label: "Ventilation", fill: "bg-steel" },
  { id: "internal", label: "Internal gains", fill: "hatch-insulation bg-[#efe3c4]" },
] as const;

const FACADE_WORD = { N: "North", E: "East", S: "South", W: "West" } as const;

export function surfaceLabel(id: string) {
  const [group, facade] = id.split("_") as [string, keyof typeof FACADE_WORD | undefined];
  if (!facade) return group === "ventilation" ? "Ventilation and infiltration" : group === "internal" ? "Internal gains" : "Roof";
  return `${FACADE_WORD[facade]} ${group}`;
}

function NoDetail({ pkg, basis }: { pkg: Package; basis: string }) {
  return <p className="text-sm text-ink-2">No heat balance is stored for {pkg.id}. {basis} Pick a Pareto (■) or single-intervention package to see it.</p>;
}

/** Diverging bars: heat into the zone (right) and out of it (left) during problem hours. */
export function HeatBalanceChart({ base, pkg, basis, detailBasis }: { base: Package; pkg: Package; basis: string; detailBasis: string }) {
  const a = base.heat_balance, b = pkg.heat_balance;
  if (!a || !b) return <NoDetail pkg={pkg} basis={detailBasis} />;
  const rows = GROUPS.map((g) => ({ ...g, a: a.kwh[g.id], b: b.kwh[g.id] }));
  const max = Math.max(1, ...rows.flatMap((r) => [Math.abs(r.a), Math.abs(r.b)]));
  const bar = (v: number, fill: string, muted: boolean) => (
    <div className="relative h-3 w-full">
      <span className="absolute inset-y-0 left-1/2 w-px bg-ink-2" aria-hidden />
      <span className={`absolute inset-y-0 ${fill} ${muted ? "opacity-45" : ""} border border-ink/30`}
        style={v >= 0 ? { left: "50%", width: `${(v / max) * 50}%` } : { right: "50%", width: `${(-v / max) * 50}%` }} />
    </div>
  );
  return (
    <div>
      <table className="w-full text-sm">
        <caption className="sr-only">Net heat into the zone during problem hours, baseline versus selected package, kWh</caption>
        <thead className="font-mono text-[10px] uppercase text-concrete-600">
          <tr><th className="text-left font-normal">Component</th><th className="w-1/2 font-normal">← out · in →</th><th className="text-right font-normal">{base.id} / {pkg.id} kWh</th></tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id} className="border-t border-concrete-200">
              <td className="py-1.5 pr-2">{r.label}</td>
              <td className="py-1.5">{bar(r.a, r.fill, true)}{bar(r.b, r.fill, false)}</td>
              <td className="py-1.5 pl-2 text-right font-mono text-xs">{num(r.a)} / {num(r.b)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-2 text-xs text-ink-2">{basis} Faded bar: baseline {base.id}; solid bar: {pkg.id}. Problem hours: {num(a.hours)} → {num(b.hours)}.</p>
    </div>
  );
}

/** Single-zone model: rank envelope surfaces by heat they add during problem hours (not rooms). */
export function ProblemSurfaces({ base, pkg, detailBasis }: { base: Package; pkg: Package; detailBasis: string }) {
  const hb = pkg.heat_balance;
  if (!hb) return <NoDetail pkg={pkg} basis={detailBasis} />;
  const total = hb.by_surface.filter((s) => s.kwh > 0).reduce((t, s) => t + s.kwh, 0) || 1;
  const baseKwh = Object.fromEntries((base.heat_balance?.by_surface ?? []).map((s) => [s.id, s.kwh]));
  const top = hb.by_surface.filter((s) => s.kwh > 0).slice(0, 5);
  if (!top.length) return <p className="text-sm text-ink-2">No surface adds heat during problem hours for {pkg.id}.</p>;
  return (
    <ol className="flex flex-col gap-2">
      {top.map((s, i) => (
        <li key={s.id} className="flex items-baseline gap-3 border-b border-concrete-200 pb-2">
          <span className="font-mono text-xs text-accent">{String(i + 1).padStart(2, "0")}</span>
          <span className="flex-1">
            <span className="font-medium">{surfaceLabel(s.id)}</span>
            <span className="block text-xs text-ink-2">
              +{num(s.kwh)} kWh during {num(hb.hours)} problem hours ({num((s.kwh / total) * 100)}% of heat in)
              {pkg.id !== base.id && <> · baseline {num(baseKwh[s.id] ?? 0)} kWh</>}
            </span>
          </span>
        </li>
      ))}
    </ol>
  );
}

export function SensitivityChart({ report }: { report: Report }) {
  const rows = report.sensitivity.rows;
  const max = Math.max(1, ...rows.map((r) => r.swing));
  return (
    <div>
      <ul className="flex flex-col gap-2">
        {rows.map((r) => (
          <li key={r.input} className="text-sm">
            <div className="flex justify-between gap-2"><span className="font-mono text-xs">{r.input}</span><span className="font-mono text-xs">±{num(r.swing / 2)} {report.objective.unit}</span></div>
            <div className="mt-1 h-2.5 bg-paper-2"><div className="h-full bg-steel" style={{ width: `${(r.swing / max) * 100}%` }} /></div>
            <div className="mt-0.5 font-mono text-[10px] text-concrete-600">
              {r.kind} {r.low} → {num(r.objective_low)} · {r.kind} {r.high} → {num(r.objective_high)}
            </div>
          </li>
        ))}
      </ul>
      <p className="mt-2 text-xs text-ink-2">{report.sensitivity.method}. Measure the top input first.</p>
    </div>
  );
}

/** What-if alternatives: Pareto packages ranked by reduction per likely BDT within a budget the user types. */
export function recommended(report: Report, budget: number | null) {
  const base = report.packages.find((p) => p.id === report.baseline_id)!;
  return report.packages
    .filter((p) => p.pareto && p.id !== base.id && (budget === null || p.cost_bdt.likely <= budget) && p.objective < base.objective)
    .map((p) => ({ p, perLakh: ((base.objective - p.objective) / Math.max(1, p.cost_bdt.likely)) * 100000 }))
    .sort((a, b) => b.perLakh - a.perLakh)
    .slice(0, 3);
}

const PRIORITY_TEXT: Record<string, string> = {
  balanced: "Balanced: largest reduction per BDT",
  comfort: "Comfort first: lowest result within budget",
  cost: "Lower cost: cheapest package reaching half of the best improvement",
};

/** The engine's own recommendation, chosen by the run's budget and priority, with traceable rationale. */
export function EngineRecommendation({ report, selected, onSelect, readOnly = false }: {
  report: Report; selected: string; onSelect: (id: string) => void; readOnly?: boolean;
}) {
  const rec = report.recommendation;
  const labels = labelsOf(report);
  const pkg = report.packages.find((p) => p.id === rec.package_id);
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap gap-2">
        <Badge tone="steel">{PRIORITY_TEXT[rec.priority] ?? rec.priority}</Badge>
        <Badge>{rec.budget_bdt ? `Budget ${bdt(0, rec.budget_bdt).replace("BDT 0 – ", "BDT ")}` : "No budget set"}</Badge>
        <Badge>{rec.feasible_count} feasible</Badge>
      </div>
      {pkg && (
        <div className={`border p-3 ${pkg.id === selected ? "border-accent bg-accent-soft" : "border-concrete-200"}`}>
          <div className="flex items-start justify-between gap-2">
            <div>
              <p className="font-mono text-xs text-accent">Recommended · {pkg.id}</p>
              <p className="font-medium">{pkg.interventions.map((id) => labels[id] ?? id).join(" + ")}</p>
            </div>
            {!readOnly && (
              <Button size="sm" variant={pkg.id === selected ? "primary" : "accent"} onClick={() => onSelect(pkg.id)} aria-pressed={pkg.id === selected}>
                {pkg.id === selected ? "Shown" : "Show in 3D"}
              </Button>
            )}
          </div>
        </div>
      )}
      <ul className="flex flex-col gap-1.5 text-sm">
        {rec.rationale.map((r, i) => (
          <li key={i} className="flex gap-2">
            <span className="text-accent" aria-hidden>▸</span>
            <span>{r.text}{r.field_path && <span className="ml-1 font-mono text-[10px] text-concrete-600" title="Field in the stored run this statement comes from">[{r.field_path}]</span>}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function WhatIfBudget({ report, budget, selected, onSelect }: {
  report: Report; budget: number | null; selected: string; onSelect: (id: string) => void;
}) {
  const recs = recommended(report, budget);
  const base = report.packages.find((p) => p.id === report.baseline_id)!;
  const labels = labelsOf(report);
  if (!recs.length) return <p className="text-sm text-ink-2">No Pareto package improves on the baseline{budget !== null ? " within this budget" : ""}.</p>;
  return (
    <ol className="flex flex-col gap-2">
      {recs.map(({ p, perLakh }) => (
        <li key={p.id} className={`flex items-start justify-between gap-3 border p-2 text-sm ${p.id === selected ? "border-accent bg-accent-soft" : "border-concrete-200"}`}>
          <span>
            <span className="font-mono text-xs text-accent">{p.id}</span> {p.interventions.map((id) => labels[id] ?? id).join(" + ")}
            <span className="block font-mono text-[11px] text-ink-2">
              {num(base.objective)} → {num(p.objective)} {report.objective.unit} · {bdt(p.cost_bdt.low, p.cost_bdt.high, p.cost_bdt.likely)} · {num(perLakh)} per lakh BDT
            </span>
          </span>
          <Button size="sm" variant={p.id === selected ? "primary" : "secondary"} onClick={() => onSelect(p.id)} aria-pressed={p.id === selected}>
            {p.id === selected ? "Shown" : "Show"}
          </Button>
        </li>
      ))}
    </ol>
  );
}

export function Caveats({ report }: { report: Report }) {
  const labels = labelsOf(report);
  if (!report.caveats.length) return null;
  return (
    <ul className="flex flex-col gap-2 text-sm">
      {report.caveats.map((c, i) => (
        <li key={i} className="border-l-2 border-partial pl-2">
          <span className="font-mono text-[11px] text-partial">{labels[c.intervention] ?? c.intervention}</span>
          <span className="block">{c.text}</span>
        </li>
      ))}
    </ul>
  );
}

const QUALITY_TONE = { high: "passed", medium: "partial", low: "failed" } as const;

export function InputQuality({ report }: { report: Report }) {
  const q = report.input_quality;
  return (
    <div className="flex flex-col gap-2 text-sm">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone={QUALITY_TONE[q.level]}>Input quality: {q.level}</Badge>
        <span className="text-xs text-ink-2">{q.provided.length} of {q.provided.length + q.defaulted.length} influential inputs supplied · geometry: {q.geometry}</span>
      </div>
      {q.measure_first.length > 0 && <p>Measure first: <span className="font-mono text-xs">{q.measure_first.join(", ")}</span> (defaulted, and the result is sensitive to them).</p>}
      <p className="text-xs text-ink-2">{q.note}</p>
    </div>
  );
}

export function ClimateCard({ report }: { report: Report }) {
  const c = report.climate;
  const rows: [string, string][] = [
    ["Daily max / min (mean)", `${num(c.mean_daily_max_c, 1)} / ${num(c.mean_daily_min_c, 1)} °C`],
    ["Peak outdoor", `${num(c.t_out_max_c, 1)} °C`],
    ["Humidity day / night", `${num(c.rh_day_mean_pct)} / ${num(c.rh_night_mean_pct)} %`],
    ["Humid nights (>85% RH)", `${num(c.night_hours_rh_above_85_pct)} % of night hours`],
    ["Wind", `${num(c.wind_mean_m_s, 1)} m/s, mostly from ${c.wind_prevailing}`],
    ["Solar on the ground", `${num(c.ghi_kwh_m2_day, 1)} kWh/m² per day`],
  ];
  return (
    <div>
      <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
        {rows.map(([k, v]) => [<dt key={`${k}t`} className="text-ink-2">{k}</dt>, <dd key={`${k}d`} className="font-mono text-xs leading-5">{v}</dd>])}
      </dl>
      <p className="mt-2 text-xs text-ink-2">
        Scenario {c.scenario.replace(/_/g, " ")}{c.heatwave_days.length ? `, stress-test week on days ${c.heatwave_days[0] + 1}–${c.heatwave_days.at(-1)! + 1}` : ""}.
        Synthetic, not measured; {c.missing_hours} missing hours. Humidity informs caveats; latent load is not modelled.
      </p>
    </div>
  );
}
