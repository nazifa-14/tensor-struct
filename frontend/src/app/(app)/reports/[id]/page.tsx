"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import { recommended, surfaceLabel } from "@/components/findings/Findings";
import { downloadJson, Provenance } from "@/components/findings/Provenance";
import { GatePanel } from "@/components/GatePanel";
import { Table } from "@/components/ui/Table";
import { Badge, Button, ErrorState, Skeleton } from "@/components/ui/primitives";
import { api, useData, type Gates, type Report } from "@/lib/api";
import { bdt, FLAG_TEXT, modeLabel, num } from "@/lib/format";
import { labelsOf } from "@/lib/packages";

export default function ReportPage() {
  const { id } = useParams<{ id: string }>();
  const report = useData(`run:${id}`, () => api.run(id));
  const gates = useData("gates", api.gates);
  return (
    <div>
      <nav aria-label="Breadcrumb" className="no-print font-mono text-xs text-ink-2">
        <Link href="/reports" className="underline">Reports</Link> / <Link href={`/runs/${id}`} className="underline">Run {id}</Link> / <span>Report</span>
      </nav>
      {report.error ? <ErrorState message={report.error} /> : report.data && gates.data
        ? <ReportBody report={report.data} gates={gates.data} />
        : <Skeleton className="mt-4 h-96" label="Preparing report" />}
    </div>
  );
}

function H2({ children }: { children: string }) {
  return <h2 className="mt-8 border-b border-ink pb-1 font-display text-lg font-semibold break-after-avoid">{children}</h2>;
}

function ReportBody({ report, gates }: { report: Report; gates: Gates }) {
  const labels = labelsOf(report);
  const base = report.packages.find((p) => p.id === report.baseline_id)!;
  const recs = recommended(report, null);
  const obj = report.objective;
  return (
    <article className="mx-auto mt-4 max-w-[860px] bg-white px-6 py-8 text-sm leading-relaxed print:max-w-none print:p-0">
      <header className="flex flex-wrap items-start justify-between gap-4 border-b-2 border-ink pb-4">
        <div>
          <p className="font-mono text-xs uppercase tracking-widest text-accent">tensor-struct · engineering report</p>
          <h1 className="mt-1 font-display text-2xl font-semibold">{report.name}</h1>
          <p className="mt-1 font-mono text-xs">run {report.run_id} · {report.created_at} · {modeLabel(report.mode)} · scenario_not_forecast</p>
        </div>
        <div className="no-print flex gap-2">
          <Button variant="primary" size="sm" onClick={() => window.print()}>Print / save PDF</Button>
          <Button size="sm" onClick={() => downloadJson(report)}>Download JSON</Button>
        </div>
      </header>

      <p className="mt-4 border-l-4 border-partial bg-paper-2 p-3">
        <strong>Positioning.</strong> Decision support, not certified engineering advice. Synthetic climate, placeholder costs,
        single-zone model not yet independently validated (gate G1). Compare options; do not read absolute values as predictions.
      </p>

      <H2>Summary</H2>
      <p>{obj.label}, baseline {base.id}: <strong className="font-mono">{num(base.objective)} {obj.unit}</strong>
        {report.mode === "free_running" && <> ({num(base.metrics.overheating_hours)} of {num(base.metrics.hours_total)} hours above the limit)</>}.</p>
      <ul className="mt-2 list-inside list-disc">
        {report.flags.map((f) => <li key={f}><span className="font-mono text-xs">{f}</span>: {FLAG_TEXT[f] ?? ""}</li>)}
      </ul>

      <H2>Recommended packages</H2>
      {recs.length === 0 ? <p>No package improves on the baseline.</p> : (
        <Table minWidth={560} rows={recs} rowKey={(r) => r.p.id} columns={[
          { key: "id", header: "Package", cell: (r) => r.p.id, mono: true },
          { key: "what", header: "Interventions", cell: (r) => r.p.interventions.map((i) => labels[i] ?? i).join(" + ") },
          { key: "obj", header: `${obj.unit} (P10–P90)`, mono: true, cell: (r) => `${num(r.p.objective)} (${r.p.uncertainty ? `${num(r.p.uncertainty.p10)}–${num(r.p.uncertainty.p90)}` : "–"})` },
          { key: "cost", header: "Cost min / likely / max", mono: true, cell: (r) => bdt(r.p.cost_bdt.low, r.p.cost_bdt.high, r.p.cost_bdt.likely) },
        ]} />
      )}
      <p className="mt-1 text-xs text-ink-2">Ranked by reduction per lakh BDT of likely cost. Costs: {report.catalog.provenance.status}, {report.catalog.provenance.source} ({report.catalog.provenance.date}, {report.catalog.provenance.region}).</p>

      <H2>Where heat comes from (baseline)</H2>
      <Table minWidth={480} rows={base.heat_balance.by_surface} rowKey={(s) => s.id} columns={[
        { key: "s", header: "Surface", cell: (s) => surfaceLabel(s.id) },
        { key: "k", header: "kWh during problem hours", cell: (s) => num(s.kwh), mono: true, align: "right" },
      ]} />
      <p className="mt-1 text-xs text-ink-2">{report.heat_balance_basis} Problem hours: {num(base.heat_balance.hours)}.</p>

      <H2>Sensitivity</H2>
      <Table minWidth={480} rows={report.sensitivity.rows} rowKey={(r) => r.input} columns={[
        { key: "i", header: "Input", cell: (r) => r.input, mono: true },
        { key: "r", header: "Range", cell: (r) => `${r.kind} ${r.low} … ${r.high}`, mono: true },
        { key: "s", header: `Swing (${obj.unit})`, cell: (r) => num(r.swing), mono: true, align: "right" },
      ]} />
      <p className="mt-1 text-xs text-ink-2">{report.sensitivity.method}.</p>

      <H2>All packages</H2>
      <Table minWidth={620} rows={[...report.packages].sort((a, b) => a.cost_bdt.likely - b.cost_bdt.likely)} rowKey={(p) => p.id} columns={[
        { key: "id", header: "Pkg", cell: (p) => <>{p.id}{p.pareto && " ■"}</>, mono: true },
        { key: "what", header: "Interventions", cell: (p) => p.interventions.map((i) => labels[i] ?? i).join(", ") || "Baseline" },
        { key: "obj", header: obj.unit, cell: (p) => num(p.objective), mono: true, align: "right" },
        { key: "cost", header: "Likely BDT", cell: (p) => num(p.cost_bdt.likely), mono: true, align: "right" },
      ]} />

      <H2>Validation gates</H2>
      <GatePanel gates={gates} />
      <p className="mt-1 font-mono text-xs">Gate snapshot {gates.snapshot.commit} · {gates.snapshot.evaluated_at}</p>

      <H2>Assumptions</H2>
      <ul className="list-inside list-disc">{report.assumptions.map((a) => <li key={a}>{a}</li>)}</ul>
      <H2>Limitations</H2>
      <ul className="list-inside list-disc">{report.limitations.map((a) => <li key={a}>{a}</li>)}</ul>
      <p className="mt-2 text-xs">Uncertainty: {report.uncertainty_method.method}, n={report.uncertainty_method.samples}; {report.uncertainty_method.inputs.join("; ")}.</p>

      <div className="mt-8"><Provenance report={report} actions={false} /></div>
      <p className="mt-4 text-center"><Badge tone="warn">scenario_not_forecast</Badge></p>
    </article>
  );
}
