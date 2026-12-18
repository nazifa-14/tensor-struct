"use client";
import { Badge, Card, ErrorState, PageHeader, Skeleton } from "@/components/ui/primitives";
import { Table } from "@/components/ui/Table";
import { api, useData } from "@/lib/api";
import { modeLabel, num } from "@/lib/format";

const UNIT: Record<string, string> = {
  roof_area_m2: "m² of roof", window_area_m2: "m² of window", floor_area_m2: "m² of floor", wall_area_m2: "m² of wall",
  ew_facade_length_m: "m of east and west facade",
};
const EFFECT: Record<string, string> = {
  roof_absorptance: "roof solar absorptance", roof_u: "roof U-value (W/m²K)", window_shading_factor: "window shading factor",
  window_shgc: "glazing SHGC", window_u: "window U-value (W/m²K)", night_vent_ach: "night ventilation (ACH)",
  wall_u: "wall U-value (W/m²K)", ew_shade_factor: "east and west sun", ach_open: "air changes with windows open",
};

export default function CatalogPage() {
  const catalog = useData("catalog", api.catalog);
  const c = catalog.data;
  return (
    <div className="flex flex-col gap-6">
      <PageHeader eyebrow="Catalog" title="Interventions, effects and cost ranges">
        What each intervention changes in the model and what it may cost. Every entry shows its source, date and region.
      </PageHeader>
      {catalog.error ? <ErrorState message={catalog.error} /> : !c ? <Skeleton /> : (
        <>
          <div className="border-l-4 border-partial bg-paper-2 p-4 text-sm">
            <p className="flex flex-wrap items-center gap-2 font-semibold"><Badge tone="warn">{c.provenance.status}</Badge> Costs and effects are placeholders</p>
            <p className="mt-1 text-ink-2">{c.provenance.source} Physical effects: {c.provenance.physical_effects} Replace with: {c.provenance.replace_with}.</p>
          </div>
          <Table minWidth={1100} rows={c.items} rowKey={(i) => i.id} caption="Intervention catalog" columns={[
            { key: "label", header: "Intervention", cell: (i) => <><span className="font-medium">{i.label}</span><span className="block font-mono text-[11px] text-concrete-600">{i.id}</span></> },
            { key: "effect", header: "Modelled effect", cell: (i) => Object.entries(i.effect).map(([k, v]) => <span key={k} className="block">{EFFECT[k] ?? k} → {v}</span>) },
            { key: "cost", header: "BDT per unit · min / likely / max", mono: true, cell: (i) => `${num(i.cost_bdt_per_unit[0])} / ${num((i.cost_bdt_per_unit[0] + i.cost_bdt_per_unit[1]) / 2)} / ${num(i.cost_bdt_per_unit[1])}` },
            { key: "unit", header: "Unit", cell: (i) => UNIT[i.quantity] ?? i.quantity },
            { key: "modes", header: "Applies to", cell: (i) => <><span className="block">{i.modes.map(modeLabel).join(", ")}</span><span className="block text-xs text-ink-2">{i.applicability}</span>{i.excludes.length > 0 && <span className="block text-xs text-partial">Not combined with {i.excludes.join(", ")}</span>}</> },
            { key: "care", header: "Maintenance and limits", cell: (i) => <><span className="block text-xs">{i.maintenance}</span><span className="block text-xs text-ink-2">{i.limitations}</span></> },
            { key: "src", header: "Source · date · region", cell: () => <span className="text-xs">{c.provenance.status} · {c.provenance.date} · {c.provenance.region}</span> },
          ]} />
          <Card eyebrow="Basis" title="How to read the costs">
            <ul className="list-inside list-disc space-y-1 text-sm text-ink-2">
              <li>Price basis: {c.price_basis}.</li>
              <li>Likely: {c.provenance.likely}</li>
              <li>Catalog version {c.version}; runs record the version they used.</li>
            </ul>
          </Card>
        </>
      )}
    </div>
  );
}
