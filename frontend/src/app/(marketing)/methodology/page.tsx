"use client";
import { Badge, ErrorState, Skeleton, Section, SectionDivider } from "@/components/ui/primitives";
import { api, useData } from "@/lib/api";
import { num } from "@/lib/format";

const STEPS = [
  {
    id: "climate",
    title: "Climate and site",
    body: "A deterministic generator produces hourly outdoor temperature and solar radiation for a hot season at Dhaka's latitude. It is synthetic, not measured, and every run is flagged as such. Sun position comes from standard solar geometry; radiation on each facade combines direct, diffuse and ground-reflected parts.",
  },
  {
    id: "geometry",
    title: "Geometry",
    body: "A rectangular footprint, number of floors, floor height and window-to-wall ratio per facade (north, east, south, west). Wall, window and roof areas follow directly; the 3D view is built from the same numbers.",
  },
  {
    id: "thermal",
    title: "Thermal physics",
    body: "The building is one lumped node with capacitance C and conductance H to outdoors: C·dT/dt = H·(To − T) + Q_solar + Q_internal − Q_cool. H covers walls, windows, roof and air exchange. Solar gains enter through glazing (SHGC × shading) and through opaque surfaces via the sol-air method. The equation is solved with implicit Euler in short sub-steps. In free-running mode occupants open windows when outdoor air is cooler; in conditioned mode windows stay closed and Q_cool holds the setpoint (sensible heat only).",
  },
  {
    id: "comfort",
    title: "Comfort",
    body: "Free-running buildings are judged against the ASHRAE 55 adaptive model, 80% acceptability upper limit, from the running mean of previous days' outdoor temperature. The objective is overheating degree-hours above that limit. Conditioned buildings are judged by cooling electricity instead, and free-running buildings never show cooling energy.",
  },
  {
    id: "optimization",
    title: "Optimization",
    body: "Every combination of catalog interventions is simulated (no sampling, no heuristics). A package is on the Pareto front when no other package is both cheaper and better. Gate G3 checks this filter against an independent implementation.",
  },
  {
    id: "uncertainty",
    title: "Uncertainty and report",
    body: "For packages on the front, uncertain inputs (window opening, infiltration, internal gains, roof absorptance) are sampled by Monte Carlo and the P10, P50 and P90 of the objective are reported. Each run stores its inputs, outputs and SHA-256 hashes of both.",
  },
];

export default function MethodologyPage() {
  const catalog = useData("catalog", api.catalog);
  const runs = useData("runs", api.runs);
  const firstId = runs.data?.[0]?.run_id ?? null;
  const report = useData(firstId && `run:${firstId}`, () => api.run(firstId!));

  return (
    <div className="mx-auto max-w-page px-4 py-4">
      <Section eyebrow="How it works" title="Methodology">
        <ol className="grid gap-px border border-concrete-200 bg-concrete-200 md:grid-cols-2">
          {STEPS.map((s, i) => (
            <li key={s.id} id={s.id} className="scroll-mt-20 bg-paper p-5">
              <p className="font-mono text-xs text-accent">STEP {i + 1}</p>
              <h3 className="font-display text-lg font-semibold">{s.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-ink-2">{s.body}</p>
            </li>
          ))}
        </ol>
      </Section>

      <SectionDivider />

      <Section id="catalog" eyebrow="Interventions" title="Catalog">
        {catalog.error ? <ErrorState message={catalog.error} /> : !catalog.data ? <Skeleton label="Skeleton catalog" /> : (
          <>
            <div className="mb-3 flex flex-wrap items-center gap-2 text-sm">
              <Badge tone="warn">{catalog.data.provenance.status}</Badge>
              <span className="text-ink-2">{catalog.data.provenance.source} {catalog.data.provenance.date}, {catalog.data.provenance.region}.</span>
            </div>
            <div className="overflow-x-auto border border-concrete-200">
              <table className="w-full min-w-[640px] text-left text-sm">
                <thead className="bg-paper-2 font-mono text-[11px] uppercase text-ink-2">
                  <tr><th className="p-2">Intervention</th><th className="p-2">Assumed effect</th><th className="p-2">Cost range (BDT per unit)</th><th className="p-2">Unit</th></tr>
                </thead>
                <tbody>
                  {catalog.data.items.map((i) => (
                    <tr key={i.id} className="border-t border-concrete-200">
                      <td className="p-2">{i.label}</td>
                      <td className="p-2 font-mono text-xs">{Object.entries(i.effect).map(([k, v]) => `${k} → ${v}`).join(", ")}</td>
                      <td className="p-2 font-mono text-xs">{num(i.cost_bdt_per_unit[0])} – {num(i.cost_bdt_per_unit[1])}</td>
                      <td className="p-2 font-mono text-xs">{i.quantity.replace("_m2", " (m²)").replaceAll("_", " ")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="mt-2 text-xs text-ink-2">Physical effects: {catalog.data.provenance.physical_effects}</p>
          </>
        )}
      </Section>

      <Section id="limitations" eyebrow="Read this" title="Limitations and positioning">
        <p className="max-w-3xl text-sm text-ink-2">
          tensor-struct is decision support for comparing retrofit options. It is not engineering certification, does not
          guarantee savings or comfort, and has not yet been validated against an independent simulation engine.
        </p>
        {report.error ? <ErrorState message={report.error} /> : !report.data ? <Skeleton label="Skeleton limitations" /> : (
          <ul className="mt-4 max-w-3xl list-inside list-disc space-y-1 text-sm">
            {report.data.limitations.map((l) => <li key={l}>{l}</li>)}
          </ul>
        )}
      </Section>
    </div>
  );
}
