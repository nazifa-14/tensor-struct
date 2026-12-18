"use client";
import Link from "next/link";
import { useState } from "react";
import { GatePanel } from "@/components/GatePanel";
import { Hero } from "@/components/landing/Hero";
import { ParetoChart } from "@/components/ParetoChart";
import { Icon, type IconName } from "@/components/shell/icons";
import { ButtonLink, ErrorState, Mono, Section, SectionDivider, Skeleton } from "@/components/ui/primitives";
import { api, useData, type Report } from "@/lib/api";
import { bdt, num } from "@/lib/format";
import { labelsOf } from "@/lib/packages";
import { defaultPackage } from "@/lib/runView";

const PIPELINE = [
  ["climate", "Climate and site", "Hourly outdoor air and sun on each facade"],
  ["geometry", "Geometry", "Traced plan, confirmed, as facades and glazing"],
  ["thermal", "Thermal physics", "Hour-by-hour indoor temperature and heat flows"],
  ["optimization", "Optimization", "Every package, then the cost–comfort front"],
  ["uncertainty", "Uncertainty and report", "P10–P90 bands, sensitivity, hashes"],
];

const CAPABILITIES: [IconName, string, string][] = [
  ["plus", "Three ways in", "Upload a plan and get an outline suggestion, trace it yourself, or type the dimensions. You confirm the geometry before anything runs."],
  ["layers", "Every combination of interventions", "Roof, walls, glazing, shading, trees and ventilation, with exclusions for options that cannot be combined."],
  ["report", "Budget-aware recommendation", "Set a budget and a priority; the optimizer recommends a package and shows the fields behind each reason."],
  ["chat", "An assistant that cites its numbers", "Ask why a package was chosen or what to do next. Every number is checked against the stored run."],
  ["shield", "Heatwave stress test", "Re-run the same building through a hotter week to see which packages hold up."],
  ["cube", "A model you can read", "Architectural 3D with solid and X-ray views, the sun, the wind and the simulated indoor temperature."],
];

const AUDIENCES = [
  ["Homeowners", "See which change matters most for a hot top floor before paying for any of them."],
  ["Students", "Inspect every input, assumption and equation behind a result."],
  ["Architects", "Compare packages on one chart with cost ranges and uncertainty side by side."],
  ["Planners", "Reproduce any result from its stored inputs and hashes."],
];

const HEAT_CARDS = [
  { id: "roof", label: "Roof", fill: "hatch-concrete" },
  { id: "windows", label: "Windows", fill: "hatch-glazing" },
  { id: "walls", label: "Walls", fill: "bg-concrete-200" },
  { id: "internal", label: "People and equipment", fill: "hatch-insulation" },
] as const;

function Problem({ report }: { report: Report }) {
  const base = report.packages.find((p) => p.id === report.baseline_id)!;
  const hb = base.heat_balance;
  if (!hb) return null;
  const heatIn = HEAT_CARDS.reduce((s, c) => s + Math.max(0, hb.kwh[c.id]), 0) || 1;
  return (
    <div className="grid gap-px border border-concrete-200 bg-concrete-200 sm:grid-cols-2 lg:grid-cols-4">
      {HEAT_CARDS.map((c) => (
        <div key={c.id} className="flex flex-col gap-3 bg-paper p-5">
          <div className={`h-16 border border-concrete-400 ${c.fill}`} aria-hidden />
          <p className="font-display text-lg font-semibold">{c.label}</p>
          <p className="font-mono text-2xl">{num(Math.max(0, (hb.kwh[c.id] / heatIn) * 100))}<span className="text-sm text-concrete-600"> % of heat in</span></p>
          <p className="font-mono text-xs text-ink-2">{num(hb.kwh[c.id])} kWh net during {num(hb.hours)} overheating hours</p>
        </div>
      ))}
      <p className="bg-paper p-4 text-sm text-ink-2 sm:col-span-2 lg:col-span-4">
        Baseline of stored run <Mono>{report.run_id}</Mono> ({report.name}). Ventilation removes {num(Math.max(0, -hb.kwh.ventilation))} kWh in the same hours.
        Synthetic climate, scenario_not_forecast.
      </p>
    </div>
  );
}

function PreviewStrip({ report }: { report: Report }) {
  const [sel, setSel] = useState(() => defaultPackage(report));
  const p = report.packages.find((x) => x.id === sel)!;
  const base = report.packages.find((x) => x.id === report.baseline_id)!;
  const labels = labelsOf(report);
  return (
    <div className="grid gap-6 lg:grid-cols-12">
      <div className="lg:col-span-8"><ParetoChart report={report} selectedId={sel} onSelect={setSel} compact /></div>
      <div className="flex flex-col justify-center gap-3 text-sm lg:col-span-4">
        <p className="font-mono text-xs uppercase tracking-widest text-accent">Package {p.id}{p.pareto ? " · on the front" : ""}</p>
        <p className="font-display text-lg font-semibold">{p.interventions.map((i) => labels[i]).join(" + ") || "Baseline"}</p>
        <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 font-mono text-xs">
          <dt className="text-concrete-600">{report.objective.unit}</dt><dd>{num(base.objective)} → {num(p.objective)}</dd>
          <dt className="text-concrete-600">P10–P90</dt><dd>{p.uncertainty ? `${num(p.uncertainty.p10)} – ${num(p.uncertainty.p90)}` : "only for Pareto packages"}</dd>
          <dt className="text-concrete-600">cost</dt><dd>{bdt(p.cost_bdt.low, p.cost_bdt.high, p.cost_bdt.likely)}</dd>
        </dl>
        <p className="text-xs text-ink-2">Click any point. {report.objective.label}; placeholder costs; run {report.run_id}.</p>
        <Link href={`/runs/${report.run_id}`} className="font-medium text-accent underline">Open the findings →</Link>
      </div>
    </div>
  );
}

export default function Home() {
  const runs = useData("runs", api.runs);
  const gates = useData("gates", api.gates);
  const row = runs.data?.find((r) => r.geometry_kind === "traced") ?? runs.data?.[0];
  const id = row?.run_id ?? null;
  const report = useData(id && `run:${id}`, () => api.run(id!));
  const viz = useData(id && `viz:${id}`, () => api.viz(id!));
  const r = report.data;

  return (
    <>
      <Hero report={r ?? null} viz={viz.data ?? null} />
      <div className="mx-auto max-w-page px-4">
        <Section eyebrow="The problem" title="Where the heat comes in">
          <p className="mb-6 max-w-2xl text-ink-2">
            Concrete roofs and walls soak up sun all day; glass lets it straight in. In a free-running building the question is which
            surface to fix first, and for how much.
          </p>
          {report.error ? <ErrorState message={report.error} /> : r ? <Problem report={r} /> : <Skeleton className="h-56" />}
        </Section>

        <SectionDivider variant="truss" />

        <Section eyebrow="How it works" title="Five steps from plan to evidence">
          <ol className="relative grid gap-6 md:grid-cols-5">
            <span className="absolute left-0 right-0 top-[11px] hidden h-px bg-ink-2 md:block" aria-hidden />
            {PIPELINE.map(([anchor, title, what], i) => (
              <li key={anchor} className="relative">
                <span className="relative z-10 flex h-6 w-6 items-center justify-center border border-ink bg-paper font-mono text-[11px]">{i + 1}</span>
                <Link href={`/methodology#${anchor}`} className="mt-3 block font-display font-semibold hover:text-accent">{title}</Link>
                <p className="mt-1 text-sm text-ink-2">{what}</p>
              </li>
            ))}
          </ol>
        </Section>

        <Section eyebrow="What it does" title="From a drawing to a decision you can defend">
          <div className="grid gap-px border border-concrete-200 bg-concrete-200 sm:grid-cols-2 lg:grid-cols-3">
            {CAPABILITIES.map(([icon, title, text]) => (
              <div key={title} className="flex flex-col gap-2 bg-paper p-5">
                <span className="flex h-9 w-9 items-center justify-center border border-accent text-accent"><Icon name={icon} size={18} /></span>
                <h3 className="font-display font-semibold">{title}</h3>
                <p className="text-sm text-ink-2">{text}</p>
              </div>
            ))}
          </div>
        </Section>

        <Section eyebrow="Live preview · stored run" title="Every package on one chart">
          {report.error ? <ErrorState message={report.error} /> : r ? <PreviewStrip report={r} /> : <Skeleton className="h-72" />}
        </Section>

        <SectionDivider variant="cubes" />

        <Section eyebrow="Trust" title="Honest gates, traceable numbers">
          <div className="grid gap-8 lg:grid-cols-12">
            <div className="lg:col-span-7">
              {gates.error ? <ErrorState message={gates.error} /> : gates.data ? <GatePanel gates={gates.data} /> : <Skeleton />}
            </div>
            <div className="flex flex-col gap-3 text-sm text-ink-2 lg:col-span-5">
              <p><strong className="text-ink">No invented numbers.</strong> Every value on this site is read from a stored run or the exported gate snapshot. Anything decorative is badged Illustrative.</p>
              <p><strong className="text-ink">Reproducible.</strong> A run&apos;s id is the start of the SHA-256 of its inputs and engine versions. Re-running the same inputs gives the same output hash.</p>
              <p><strong className="text-ink">Not yet independently validated.</strong> G2 and G3 check the code against analytic solutions and itself; whether the physics matches real buildings waits on G1.</p>
              <ul className="space-y-1">
                {(runs.data ?? []).map((x) => <li key={x.run_id}><Mono>{x.run_id} · out {x.output_sha256.slice(0, 16)}…</Mono></li>)}
              </ul>
              <Link href="/validation" className="font-medium text-accent underline">Validation details →</Link>
            </div>
          </div>
        </Section>

        <Section eyebrow="Who it is for" title="For people deciding what to fix first">
          <div className="grid gap-px border border-concrete-200 bg-concrete-200 sm:grid-cols-2 lg:grid-cols-4">
            {AUDIENCES.map(([who, why]) => (
              <div key={who} className="bg-paper p-5">
                <h3 className="font-display font-semibold">{who}</h3>
                <p className="mt-1 text-sm text-ink-2">{why}</p>
              </div>
            ))}
          </div>
        </Section>

        <section className="hatch-concrete my-6 border border-concrete-200 p-1" aria-label="Limitations and positioning">
          <div className="bg-paper p-6">
            <p className="font-mono text-xs uppercase tracking-widest text-partial">Limitations and positioning</p>
            <p className="mt-2 max-w-3xl">
              Decision support, not certified engineering advice. The demo uses synthetic weather, placeholder costs and a simplified
              single-zone model that has not yet passed independent validation. Use it to compare options, then confirm with a qualified professional.
            </p>
            <Link href="/methodology#limitations" className="mt-3 inline-block text-sm text-accent underline">Full limitations</Link>
          </div>
        </section>

        <section className="my-16 flex flex-col items-start gap-5 border-t border-concrete-200 pt-12 md:flex-row md:items-center md:justify-between">
          <h2 className="max-w-xl font-display text-2xl font-semibold tracking-tight">Bring a plan, or explore the stored runs first.</h2>
          <div className="flex gap-3">
            <ButtonLink href="/analyze" variant="primary">Start an analysis</ButtonLink>
            <ButtonLink href="/runs">Browse runs</ButtonLink>
          </div>
        </section>
      </div>
    </>
  );
}
