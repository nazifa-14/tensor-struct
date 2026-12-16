"use client";
import Link from "next/link";
import { GatePanel } from "@/components/GatePanel";
import { MassingView } from "@/components/MassingView";
import { ParetoChart } from "@/components/ParetoChart";
import { ErrorState, Skeleton, Mono, Section, SectionDivider } from "@/components/ui/primitives";
import { api, useData } from "@/lib/api";
import { hourLabel, num } from "@/lib/format";
import { hottestHour, sunAt, tempRange } from "@/lib/runView";

const PIPELINE = [
  ["climate", "Climate and site"],
  ["geometry", "Geometry"],
  ["thermal", "Thermal physics"],
  ["optimization", "Optimization"],
  ["uncertainty", "Uncertainty and report"],
];

const AUDIENCES = [
  ["Homeowners", "See which changes matter most for a hot top floor before paying for any of them."],
  ["Students", "Inspect every input, assumption and equation behind each result."],
  ["Architects", "Compare packages on one chart with cost ranges and uncertainty side by side."],
  ["Planners", "Reproduce any result from its stored inputs and hashes."],
];

export default function Home() {
  const runs = useData("runs", api.runs);
  const gates = useData("gates", api.gates);
  const first = runs.data?.find((r) => r.mode === "free_running") ?? runs.data?.[0];
  const id = first?.run_id ?? null;
  const report = useData(id && `run:${id}`, () => api.run(id!));
  const viz = useData(id && `viz:${id}`, () => api.viz(id!));
  const v = viz.data;
  const r = report.data;
  const hour = v && r ? hottestHour(v, r.baseline_id) : 0;

  return (
    <div className="mx-auto max-w-page px-4">
      <section className="relative grid items-center gap-8 py-12 lg:grid-cols-[1fr_1.1fr] lg:py-20">
        <svg className="pointer-events-none absolute inset-0 -z-10 h-full w-full text-concrete-400" aria-hidden>
          <line x1="0" y1="85%" x2="100%" y2="85%" stroke="currentColor" pathLength={1} className="draw-line" />
          <line x1="8%" y1="0" x2="8%" y2="100%" stroke="currentColor" pathLength={1} className="draw-line" />
          <line x1="0" y1="100%" x2="60%" y2="0" stroke="currentColor" strokeDasharray="2 6" opacity={0.6} />
        </svg>
        <div className="blueprint absolute inset-0 -z-20 opacity-70" aria-hidden />
        <div>
          <p className="font-mono text-xs uppercase tracking-widest text-accent">Thermal retrofit decision support · demo</p>
          <h1 className="mt-3 font-display text-4xl font-semibold leading-tight tracking-tight md:text-5xl">
            See which retrofit keeps a concrete building cooler, and what it costs.
          </h1>
          <p className="mt-4 max-w-xl text-ink-2">
            tensor-struct simulates a building hour by hour, tries every combination of interventions, and shows the
            cost-versus-comfort trade-off with uncertainty bands. Every number on this site comes from a stored run you
            can trace by its hash.
          </p>
          <div className="mt-6 flex flex-wrap gap-3">
            <Link href={id ? `/runs/${id}` : "/runs"} className="chamfer bg-ink px-5 py-3 text-sm font-medium text-paper hover:bg-accent">
              Explore the demo run
            </Link>
            <Link href="/methodology" className="border border-ink px-5 py-3 text-sm font-medium hover:bg-paper-2">
              Read the methodology
            </Link>
          </div>
        </div>
        <div>
          {viz.error ? <ErrorState message={viz.error} /> : v && r ? (
            <MassingView className="h-[340px] md:h-[420px]" building={v.building} interventions={[]}
              tempC={v.series.t_in[r.baseline_id][hour]} tempRange={tempRange(v)} sun={sunAt(v, hour)}
              caption={<>run {r.run_id} · baseline · hottest hour ({hourLabel(v.series.start_doy, hour)}) · synthetic climate</>} />
          ) : <Skeleton label="Skeleton 3D model from stored run" />}
        </div>
      </section>

      <SectionDivider />

      <Section eyebrow="How it works" title="From climate to a ranked set of packages">
        <ol className="grid gap-px border border-concrete-200 bg-concrete-200 sm:grid-cols-2 lg:grid-cols-5">
          {PIPELINE.map(([anchor, title], i) => (
            <li key={anchor} className="bg-paper">
              <Link href={`/methodology#${anchor}`} className="flex h-full flex-col gap-2 p-4 hover:bg-paper-2">
                <span className="font-mono text-xs text-accent">0{i + 1}</span>
                <span className="font-display font-semibold">{title}</span>
                <span className="text-xs text-ink-2 underline">How this step works</span>
              </Link>
            </li>
          ))}
        </ol>
      </Section>

      <Section eyebrow="Live preview, stored run" title="Cost against overheating, every package">
        {report.error ? <ErrorState message={report.error} /> : !r ? <Skeleton /> : (
          <div className="grid gap-6 lg:grid-cols-[1.4fr_1fr]">
            <ParetoChart report={r} compact />
            <div className="flex flex-col justify-center gap-3 text-sm text-ink-2">
              <p>
                <strong className="text-ink">{r.name}.</strong> {r.packages.filter((p) => p.pareto).length} of {r.packages.length} packages
                are on the Pareto front: no other package is both cheaper and better.
              </p>
              <p>Baseline: {num(r.packages.find((p) => p.id === r.baseline_id)!.objective)} {r.objective.unit} ({r.objective.label}).</p>
              <p>Steel bars show the P10–P90 range from {r.uncertainty_method.samples} Monte Carlo samples.</p>
              <Link href={`/runs/${r.run_id}`} className="font-medium text-accent underline">Open the full run →</Link>
            </div>
          </div>
        )}
      </Section>

      <Section eyebrow="Trust" title="Honest gates, traceable numbers">
        <div className="grid gap-6 lg:grid-cols-[1.4fr_1fr]">
          {gates.error ? <ErrorState message={gates.error} /> : gates.data ? <GatePanel gates={gates.data} /> : <Skeleton label="Skeleton gate snapshot" />}
          <div className="flex flex-col gap-3 text-sm text-ink-2">
            <p><strong className="text-ink">No invented numbers.</strong> Values shown here are read from stored run files. Gate statuses are computed from evidence, never typed in.</p>
            <p><strong className="text-ink">Reproducible.</strong> Each run is identified by a hash of its inputs and engine versions; re-running it gives the same output hash.</p>
            <ul className="space-y-1">
              {(runs.data ?? []).map((row) => (
                <li key={row.run_id}><Mono>{row.run_id} · out {row.output_sha256.slice(0, 16)}…</Mono></li>
              ))}
            </ul>
          </div>
        </div>
      </Section>

      <Section eyebrow="Who it is for" title="Built for people deciding what to fix first">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {AUDIENCES.map(([who, why]) => (
            <div key={who} className="chamfer bg-paper-2 p-4">
              <h3 className="font-display font-semibold">{who}</h3>
              <p className="mt-1 text-sm text-ink-2">{why}</p>
            </div>
          ))}
        </div>
      </Section>

      <section className="hatch my-8 border border-concrete-200 p-1">
        <div className="bg-paper p-6">
          <p className="font-mono text-xs uppercase tracking-widest text-partial">Limitations and positioning</p>
          <p className="mt-2 max-w-3xl text-sm">
            This is decision support, not certified engineering advice. The demo uses synthetic weather, placeholder
            costs and a simplified single-zone model that has not yet passed independent validation (gate G1).
            Use it to compare options, then confirm with a qualified professional.
          </p>
          <Link href="/methodology#limitations" className="mt-3 inline-block text-sm text-accent underline">Full limitations</Link>
        </div>
      </section>

      <section className="my-12 flex flex-col items-start gap-4 border-t border-concrete-200 pt-10 md:flex-row md:items-center md:justify-between">
        <h2 className="font-display text-2xl font-semibold">Look at a run end to end.</h2>
        <Link href="/runs" className="chamfer bg-ink px-5 py-3 text-sm font-medium text-paper hover:bg-accent">Browse stored runs</Link>
      </section>
    </div>
  );
}
