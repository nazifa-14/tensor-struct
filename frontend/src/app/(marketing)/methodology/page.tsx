"use client";
import Link from "next/link";
import type { ReactNode } from "react";
import { ErrorState, Section, SectionDivider, Skeleton } from "@/components/ui/primitives";
import { api, useData } from "@/lib/api";

function Eq({ children }: { children: ReactNode }) {
  return <p className="my-3 overflow-x-auto border-l-2 border-accent bg-paper-2 px-4 py-2 font-mono text-sm">{children}</p>;
}

const STEPS: { id: string; title: string; body: ReactNode }[] = [
  {
    id: "climate", title: "Climate and site",
    body: (<>
      <p>A deterministic generator produces hourly outdoor temperature and solar radiation for a hot season at Dhaka&apos;s latitude. It is synthetic, not measured; every run is flagged <code>SYNTHETIC_CLIMATE_NOT_MEASURED</code> and <code>scenario_not_forecast</code>.</p>
      <p>Sun position comes from standard solar geometry (declination, hour angle). Radiation on each facade combines direct, diffuse and ground-reflected parts:</p>
      <Eq>I_facade = DNI · max(0, cos θ) + ½ · DHI + ½ · 0.2 · GHI</Eq>
    </>),
  },
  {
    id: "geometry", title: "Geometry",
    body: (<>
      <p>You trace the outline, windows and doors on a scaled plan, then confirm. Unconfirmed geometry never becomes a building: the engine rejects a run unless it carries the hash returned by the confirm step.</p>
      <p>Each outline edge is assigned to the facade its outward normal faces (N, E, S or W, after rotating for north). The engine simulates an equivalent rectangle with the same facade length per orientation and the traced window-to-wall ratios; the 3D view keeps your traced shape as a schematic massing.</p>
    </>),
  },
  {
    id: "thermal", title: "Thermal physics",
    body: (<>
      <p>The building is one lumped node (1R1C): air and thermal mass share temperature T, coupled to outdoor air T<sub>o</sub> by conductance H.</p>
      <Eq>C · dT/dt = H · (T_o − T) + Q_solar + Q_internal − Q_cool</Eq>
      <p>H covers walls, windows and roof (U·A) plus air exchange (ρc<sub>p</sub>·V·ACH/3600). Solar gains enter through glazing (SHGC × shading) and opaque surfaces (sol-air, U·A·α·R<sub>se</sub>·I). The equation is solved with implicit Euler in 10-minute steps. Free-running: occupants open windows when outdoor air is cooler. Conditioned: windows stay closed and Q<sub>cool</sub> holds the setpoint (sensible heat only).</p>
      <p>The engine also returns the heat flow through each surface. These close the energy balance exactly (checked by gate G2), which is what the findings&apos; heat-gain breakdown is built from.</p>
    </>),
  },
  {
    id: "comfort", title: "Comfort",
    body: (<>
      <p>Free-running buildings are judged against the ASHRAE 55 adaptive model, 80% acceptability upper limit, from the 7-day running mean of outdoor temperature:</p>
      <Eq>T_upper = 0.31 · T_pma + 17.8 + 3.5 °C</Eq>
      <p>The objective is overheating degree-hours above that limit. Conditioned buildings are judged by sensible cooling electricity instead. Free-running buildings never show cooling energy.</p>
    </>),
  },
  {
    id: "optimization", title: "Optimization",
    body: <p>Every combination of catalog interventions is simulated: no sampling, no heuristics. A package is on the Pareto front when no other package is both cheaper (likely cost) and better. Gate G3 checks this filter against an independent implementation.</p>,
  },
  {
    id: "uncertainty", title: "Uncertainty and report",
    body: <p>For Pareto packages, uncertain inputs (window opening, infiltration, internal gains, roof absorptance) are sampled by Monte Carlo and P10/P50/P90 of the objective are reported. A one-at-a-time swing on the baseline ranks which input to measure first. Each run stores its inputs, outputs and SHA-256 hashes of both.</p>,
  },
];

export default function MethodologyPage() {
  const runs = useData("runs", api.runs);
  const firstId = runs.data?.[0]?.run_id ?? null;
  const report = useData(firstId && `run:${firstId}`, () => api.run(firstId!));
  return (
    <div className="mx-auto max-w-page px-4">
      <Section eyebrow="Methodology" title="How the engines work">
        <p className="max-w-3xl text-lg text-ink-2">Six steps, each with its assumptions stated. Equations are given at a readable level; the code in <code className="font-mono text-sm">backend/engine/</code> is the reference.</p>
        <nav aria-label="On this page" className="mt-6 flex flex-wrap gap-2">
          {STEPS.map((s) => <a key={s.id} href={`#${s.id}`} className="border border-concrete-400 px-3 py-1 text-sm hover:border-accent">{s.title}</a>)}
          <a href="#limitations" className="border border-concrete-400 px-3 py-1 text-sm hover:border-accent">Limitations</a>
        </nav>
      </Section>
      {STEPS.map((s, i) => (
        <section key={s.id} id={s.id} className="grid scroll-mt-24 gap-4 border-t border-concrete-200 py-10 lg:grid-cols-12">
          <div className="lg:col-span-4">
            <p className="font-mono text-xs text-accent">STEP {String(i + 1).padStart(2, "0")}</p>
            <h2 className="font-display text-2xl font-semibold tracking-tight">{s.title}</h2>
          </div>
          <div className="max-w-2xl space-y-3 text-ink-2 lg:col-span-8">{s.body}</div>
        </section>
      ))}
      <SectionDivider variant="cut" />
      <Section id="limitations" eyebrow="Read this" title="Limitations and positioning">
        <p className="max-w-3xl text-ink-2">
          tensor-struct is decision support for comparing retrofit options. It is not engineering certification, does not guarantee savings
          or comfort, and has not yet been validated against an independent simulation engine. Intervention costs and effects come from the
          <Link href="/catalog" className="mx-1 underline">catalog</Link>, where placeholders are labelled.
        </p>
        {report.error ? <ErrorState message={report.error} /> : !report.data ? <Skeleton className="mt-4 h-40" label="Loading limitations" /> : (
          <ul className="mt-4 max-w-3xl list-inside list-disc space-y-1">
            {report.data.limitations.map((l) => <li key={l}>{l}</li>)}
          </ul>
        )}
        <p className="mt-2 font-mono text-xs text-ink-2">{report.data && `As recorded in stored run ${report.data.run_id}.`}</p>
      </Section>
    </div>
  );
}
