"use client";
import { Badge, Card, Skeleton } from "@/components/ui/primitives";
import { api, useData } from "@/lib/api";
import { num } from "@/lib/format";

export interface Context {
  name: string;
  mode: "free_running" | "conditioned";
  buildingType: string;
  scenario: string;
  priority: "balanced" | "comfort" | "cost";
  budget: number | null;
  values: Record<string, number>;
}

const SCENARIOS = [
  ["typical_hot_season", "Typical hot season"],
  ["heatwave_stress_test", "Heatwave stress test (+3.5 °C week)"],
] as const;
const PRIORITIES = [
  ["balanced", "Balanced", "Largest improvement per BDT"],
  ["comfort", "Comfort first", "Best result that fits the budget"],
  ["cost", "Lower cost", "Cheapest package reaching half of the best improvement"],
] as const;
const TYPE_LABEL: Record<string, string> = { house: "House", apartment: "Apartment", classroom: "Classroom", office: "Office" };

function ClimatePreview({ scenario }: { scenario: string }) {
  const c = useData(`climate:${scenario}`, () => api.climate(scenario));
  if (c.error) return <p className="text-xs text-failed">{c.error}</p>;
  if (!c.data) return <Skeleton className="h-24" label="Loading climate" />;
  const s = c.data.summary, d = c.data.daily;
  const lo = Math.min(...d.t_min), hi = Math.max(...d.t_max);
  const y = (v: number) => 46 - ((v - lo) / (hi - lo || 1)) * 42;
  const x = (i: number) => (i / (d.t_max.length - 1)) * 300;
  return (
    <div className="flex flex-col gap-2">
      <svg viewBox="0 0 300 50" className="h-16 w-full" role="img" aria-label={`Daily outdoor temperature range, ${num(lo)} to ${num(hi)} °C`}>
        <polygon fill="rgb(166 70 31 / 0.15)" points={[...d.t_max.map((v, i) => `${x(i)},${y(v)}`), ...d.t_min.map((v, i) => `${x(i)},${y(v)}`).reverse()].join(" ")} />
        <polyline fill="none" stroke="var(--color-accent)" strokeWidth="1" points={d.t_max.map((v, i) => `${x(i)},${y(v)}`).join(" ")} />
        {s.heatwave_days.length > 0 && <rect x={x(s.heatwave_days[0])} width={x(s.heatwave_days.at(-1)!) - x(s.heatwave_days[0])} y={0} height={50} fill="rgb(161 43 43 / 0.08)" />}
      </svg>
      <p className="font-mono text-[11px] text-ink-2">
        {s.days} days · daily max {num(s.mean_daily_max_c, 1)} °C (peak {num(s.t_out_max_c, 1)}) · nights {num(s.mean_daily_min_c, 1)} °C ·
        RH day {num(s.rh_day_mean_pct)}% / night {num(s.rh_night_mean_pct)}% · wind {num(s.wind_mean_m_s, 1)} m/s from {s.wind_prevailing}
      </p>
    </div>
  );
}

type Field = { key: string; label: string; unit: string; step: number; min: number; max: number; note?: string; uncertain?: boolean };

const GROUPS: { title: string; eyebrow: string; fields: Field[] }[] = [
  {
    eyebrow: "Construction", title: "Construction and materials", fields: [
      { key: "wall_u", label: "Wall U-value", unit: "W/m²K", step: 0.1, min: 0.2, max: 5 },
      { key: "roof_u", label: "Roof U-value", unit: "W/m²K", step: 0.1, min: 0.2, max: 5 },
      { key: "roof_absorptance", label: "Roof solar absorptance", unit: "0–1", step: 0.05, min: 0.1, max: 0.95, note: "Uncertain: varied ±0.1 in Monte Carlo", uncertain: true },
      { key: "wall_absorptance", label: "Wall solar absorptance", unit: "0–1", step: 0.05, min: 0.1, max: 0.95 },
      { key: "thermal_mass_kj_m2k", label: "Effective thermal mass", unit: "kJ/m²K", step: 5, min: 50, max: 400 },
    ],
  },
  {
    eyebrow: "Openings", title: "Glazing, shading and ventilation", fields: [
      { key: "window_u", label: "Window U-value", unit: "W/m²K", step: 0.1, min: 0.8, max: 6.5 },
      { key: "window_shgc", label: "Glazing SHGC", unit: "0–1", step: 0.05, min: 0.1, max: 0.9 },
      { key: "window_shading_factor", label: "Existing shading factor", unit: "0–1 (1 = none)", step: 0.05, min: 0.1, max: 1 },
      { key: "window_open_fraction", label: "Window open fraction", unit: "0–1", step: 0.05, min: 0, max: 1, note: "Uncertain: sampled 0.2–1.0 in Monte Carlo", uncertain: true },
      { key: "ach_open", label: "Air changes with windows open", unit: "1/h", step: 0.5, min: 0, max: 30 },
      { key: "ach_infiltration", label: "Infiltration", unit: "1/h", step: 0.1, min: 0.1, max: 5, note: "Uncertain: scaled ×0.5–1.5", uncertain: true },
    ],
  },
  {
    eyebrow: "Use", title: "Occupancy and equipment", fields: [
      { key: "internal_gains_w_m2", label: "Internal gains", unit: "W/m²", step: 0.5, min: 0, max: 30, note: "Uncertain: scaled ×0.7–1.3", uncertain: true },
    ],
  },
];
const COOLING: Field[] = [
  { key: "cooling_setpoint_c", label: "Cooling setpoint", unit: "°C", step: 0.5, min: 22, max: 30 },
  { key: "cooling_cop", label: "Cooling COP", unit: "–", step: 0.1, min: 1.5, max: 6 },
];

const PROVENANCE = "Engine default: assumed typical Dhaka reinforced-concrete construction, not measured.";

export function ContextForm({ ctx, defaults, buildingTypes, onChange }: {
  ctx: Context; defaults: Record<string, number>; buildingTypes: Record<string, number>; onChange: (c: Context) => void;
}) {
  const setType = (t: string) => {
    // keep a user-edited gains value; otherwise follow the new building type's default
    const gains = ctx.values.internal_gains_w_m2 === buildingTypes[ctx.buildingType] ? buildingTypes[t] : ctx.values.internal_gains_w_m2;
    onChange({ ...ctx, buildingType: t, values: { ...ctx.values, internal_gains_w_m2: gains } });
  };
  const set = (key: string, v: number) => onChange({ ...ctx, values: { ...ctx.values, [key]: v } });
  const input = (f: Field) => {
    const v = ctx.values[f.key];
    const isDefault = v === defaults[f.key];
    return (
      <label key={f.key} className="flex flex-col gap-1 text-sm">
        <span className="flex flex-wrap items-center gap-2">
          {f.label}
          {isDefault ? <Badge title={PROVENANCE}>default</Badge> : <Badge tone="accent">edited</Badge>}
          {f.uncertain && <Badge tone="steel">uncertain</Badge>}
        </span>
        <span className="flex items-center gap-2">
          <input type="number" value={v} step={f.step} min={f.min} max={f.max}
            onChange={(e) => e.target.value !== "" && set(f.key, Number(e.target.value))}
            className="w-28 border border-concrete-400 bg-paper px-2 py-1 font-mono text-sm" aria-describedby={`${f.key}-unit`} />
          <span id={`${f.key}-unit`} className="font-mono text-xs text-ink-2">{f.unit}</span>
        </span>
        {f.note && <span className="text-xs text-ink-2">{f.note}</span>}
      </label>
    );
  };

  return (
    <div className="flex flex-col gap-4">
      <Card eyebrow="Site" title="Location, climate and scenario">
        <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
          <dt className="text-ink-2">Location</dt><dd>Dhaka (latitude 23.8° N)</dd>
          <dt className="text-ink-2">Weather</dt><dd>Synthetic hot season, 61 days from 1 April. Not measured data; licensed EPW data replaces it later.</dd>
        </dl>
        <fieldset className="mt-3 flex flex-col gap-1 text-sm">
          <legend className="mb-1">Scenario <Badge tone="warn">scenario_not_forecast</Badge></legend>
          {SCENARIOS.map(([id, label]) => (
            <label key={id} className="flex items-center gap-2"><input type="radio" name="scenario" checked={ctx.scenario === id} onChange={() => onChange({ ...ctx, scenario: id })} /> {label}</label>
          ))}
        </fieldset>
        <div className="mt-3"><ClimatePreview scenario={ctx.scenario} /></div>
      </Card>
      <Card eyebrow="Run" title="Name and operating mode">
        <div className="flex flex-col gap-3">
          <label className="flex flex-col gap-1 text-sm">Run name
            <input value={ctx.name} maxLength={80} onChange={(e) => onChange({ ...ctx, name: e.target.value })} className="border border-concrete-400 bg-paper px-2 py-1" />
          </label>
          <label className="flex flex-col gap-1 text-sm">Building type
            <select value={ctx.buildingType} onChange={(e) => setType(e.target.value)} className="w-48 border border-concrete-400 bg-paper px-2 py-1">
              {Object.keys(buildingTypes).map((t) => <option key={t} value={t}>{TYPE_LABEL[t] ?? t}</option>)}
            </select>
            <span className="text-xs text-ink-2">Sets the default internal gains ({num(buildingTypes[ctx.buildingType], 1)} W/m², assumed typical occupancy).</span>
          </label>
          <fieldset className="flex flex-col gap-1 text-sm">
            <legend className="mb-1">Cooling</legend>
            <label className="flex items-center gap-2"><input type="radio" name="mode" checked={ctx.mode === "free_running"} onChange={() => onChange({ ...ctx, mode: "free_running" })} /> Free-running (fans and windows only) — judged on overheating; no cooling energy shown</label>
            <label className="flex items-center gap-2"><input type="radio" name="mode" checked={ctx.mode === "conditioned"} onChange={() => onChange({ ...ctx, mode: "conditioned" })} /> Air-conditioned — judged on sensible cooling electricity</label>
          </fieldset>
          {ctx.mode === "conditioned" && <div className="grid gap-3 sm:grid-cols-2">{COOLING.map(input)}</div>}
        </div>
      </Card>
      {GROUPS.map((g) => (
        <Card key={g.title} eyebrow={g.eyebrow} title={g.title}>
          <div className="grid gap-4 sm:grid-cols-2">{g.fields.map(input)}</div>
        </Card>
      ))}
      <Card eyebrow="Objectives" title="Budget and priority">
        <fieldset className="mb-4 flex flex-col gap-1 text-sm">
          <legend className="mb-1">What matters most?</legend>
          {PRIORITIES.map(([id, label, hint]) => (
            <label key={id} className="flex items-start gap-2">
              <input type="radio" name="priority" className="mt-1" checked={ctx.priority === id} onChange={() => onChange({ ...ctx, priority: id })} />
              <span>{label} <span className="text-xs text-ink-2">— {hint}</span></span>
            </label>
          ))}
        </fieldset>
        <label className="flex flex-col gap-1 text-sm">Budget for retrofit (likely cost, BDT), optional
          <input type="number" min={0} step={10000} value={ctx.budget ?? ""} placeholder="No limit"
            onChange={(e) => onChange({ ...ctx, budget: e.target.value ? Number(e.target.value) : null })}
            className="w-40 border border-concrete-400 bg-paper px-2 py-1 font-mono" />
          <span className="text-xs text-ink-2">The optimizer only recommends packages within it; costs are placeholder ranges.</span>
        </label>
      </Card>
      <p className="text-xs text-ink-2">{PROVENANCE}</p>
    </div>
  );
}
