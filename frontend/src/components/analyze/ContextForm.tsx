"use client";
import { Badge, Card } from "@/components/ui/primitives";

export interface Context {
  name: string;
  mode: "free_running" | "conditioned";
  budget: number | null;
  values: Record<string, number>;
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

export function ContextForm({ ctx, defaults, onChange }: { ctx: Context; defaults: Record<string, number>; onChange: (c: Context) => void }) {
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
          <dt className="text-ink-2">Weather</dt><dd>Synthetic hot-season climate, 61 days from 1 April. Not measured data.</dd>
          <dt className="text-ink-2">Scenario</dt><dd><Badge tone="warn">scenario_not_forecast</Badge> synthetic_hot_season_demo (the only scenario until licensed EPW data is added)</dd>
        </dl>
      </Card>
      <Card eyebrow="Run" title="Name and operating mode">
        <div className="flex flex-col gap-3">
          <label className="flex flex-col gap-1 text-sm">Run name
            <input value={ctx.name} maxLength={80} onChange={(e) => onChange({ ...ctx, name: e.target.value })} className="border border-concrete-400 bg-paper px-2 py-1" />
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
      <Card eyebrow="Objectives" title="Budget">
        <label className="flex flex-col gap-1 text-sm">Budget for retrofit (likely cost, BDT), optional
          <input type="number" min={0} step={10000} value={ctx.budget ?? ""} placeholder="No limit"
            onChange={(e) => onChange({ ...ctx, budget: e.target.value ? Number(e.target.value) : null })}
            className="w-40 border border-concrete-400 bg-paper px-2 py-1 font-mono" />
          <span className="text-xs text-ink-2">Shown as a constraint on the findings chart; costs are placeholder ranges.</span>
        </label>
      </Card>
      <p className="text-xs text-ink-2">{PROVENANCE}</p>
    </div>
  );
}
