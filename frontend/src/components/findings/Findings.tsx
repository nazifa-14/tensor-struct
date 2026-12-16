"use client";
import type { Package, Report } from "@/lib/api";
import { bdt, num } from "@/lib/format";
import { Button } from "@/components/ui/primitives";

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

/** Diverging bars: heat into the zone (right) and out of it (left) during problem hours. */
export function HeatBalanceChart({ base, pkg, basis }: { base: Package; pkg: Package; basis: string }) {
  const rows = GROUPS.map((g) => ({ ...g, a: base.heat_balance.kwh[g.id], b: pkg.heat_balance.kwh[g.id] }));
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
      <p className="mt-2 text-xs text-ink-2">{basis} Faded bar: baseline {base.id}; solid bar: {pkg.id}. Problem hours: {num(base.heat_balance.hours)} → {num(pkg.heat_balance.hours)}.</p>
    </div>
  );
}

/** Single-zone model: rank envelope surfaces by heat they add during problem hours (not rooms). */
export function ProblemSurfaces({ base, pkg }: { base: Package; pkg: Package }) {
  const total = pkg.heat_balance.by_surface.filter((s) => s.kwh > 0).reduce((t, s) => t + s.kwh, 0) || 1;
  const baseKwh = Object.fromEntries(base.heat_balance.by_surface.map((s) => [s.id, s.kwh]));
  const top = pkg.heat_balance.by_surface.filter((s) => s.kwh > 0).slice(0, 5);
  if (!top.length) return <p className="text-sm text-ink-2">No surface adds heat during problem hours for {pkg.id}.</p>;
  return (
    <ol className="flex flex-col gap-2">
      {top.map((s, i) => (
        <li key={s.id} className="flex items-baseline gap-3 border-b border-concrete-200 pb-2">
          <span className="font-mono text-xs text-accent">{String(i + 1).padStart(2, "0")}</span>
          <span className="flex-1">
            <span className="font-medium">{surfaceLabel(s.id)}</span>
            <span className="block text-xs text-ink-2">
              +{num(s.kwh)} kWh during {num(pkg.heat_balance.hours)} problem hours ({num((s.kwh / total) * 100)}% of heat in)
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

/** Pareto packages ranked by objective reduction per likely BDT, within the budget if one is set. */
export function recommended(report: Report, budget: number | null) {
  const base = report.packages.find((p) => p.id === report.baseline_id)!;
  return report.packages
    .filter((p) => p.pareto && p.id !== base.id && (budget === null || p.cost_bdt.likely <= budget) && p.objective < base.objective)
    .map((p) => ({ p, perLakh: ((base.objective - p.objective) / Math.max(1, p.cost_bdt.likely)) * 100000 }))
    .sort((a, b) => b.perLakh - a.perLakh)
    .slice(0, 3);
}

export function Recommendations({ report, budget, labels, selected, onSelect }: {
  report: Report; budget: number | null; labels: Record<string, string>; selected: string; onSelect: (id: string) => void;
}) {
  const recs = recommended(report, budget);
  const base = report.packages.find((p) => p.id === report.baseline_id)!;
  if (!recs.length) return <p className="text-sm text-ink-2">No Pareto package improves on the baseline{budget !== null ? " within this budget" : ""}.</p>;
  return (
    <ol className="flex flex-col gap-3">
      {recs.map(({ p, perLakh }, i) => (
        <li key={p.id} className={`border p-3 ${p.id === selected ? "border-accent bg-accent-soft" : "border-concrete-200"}`}>
          <div className="flex items-start justify-between gap-2">
            <div>
              <p className="font-mono text-xs text-accent">#{i + 1} · {p.id}</p>
              <p className="text-sm font-medium">{p.interventions.map((id) => labels[id] ?? id).join(" + ")}</p>
            </div>
            <Button size="sm" variant={p.id === selected ? "primary" : "secondary"} onClick={() => onSelect(p.id)} aria-pressed={p.id === selected}>
              {p.id === selected ? "Shown" : "Show"}
            </Button>
          </div>
          <dl className="mt-2 grid grid-cols-2 gap-x-3 gap-y-0.5 font-mono text-[11px]">
            <dt className="text-concrete-600">{report.objective.unit} vs baseline</dt><dd>{num(base.objective)} → {num(p.objective)}</dd>
            <dt className="text-concrete-600">P10–P90</dt><dd>{p.uncertainty ? `${num(p.uncertainty.p10)} – ${num(p.uncertainty.p90)}` : "–"}</dd>
            <dt className="text-concrete-600">cost min/likely/max</dt><dd>{bdt(p.cost_bdt.low, p.cost_bdt.high, p.cost_bdt.likely)}</dd>
            <dt className="text-concrete-600">reduction per lakh BDT</dt><dd>{num(perLakh)} {report.objective.unit}</dd>
          </dl>
        </li>
      ))}
    </ol>
  );
}
