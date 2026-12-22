"use client";
import { Card, ErrorState, PageHeader, Skeleton, StatusBadge } from "@/components/ui/primitives";
import { Table } from "@/components/ui/Table";
import { api, useData, type Gates } from "@/lib/api";

const MEANING: Record<string, string> = {
  G1: "Compares the thermal engine with EnergyPlus on published ASHRAE 140 cases, using ASHRAE Guideline 14 hourly limits (CVRMSE ≤ 30%, |NMBE| ≤ 10%) and one held-out case. Only genuine EnergyPlus-generated references count.",
  G2: "Checks the thermal engine against closed-form solutions: steady state, free exponential decay, conditioned load, and energy-balance closure on a realistic week.",
  G3: "Cross-checks the Pareto filter against an independent implementation, confirms every package is enumerated, and confirms identical inputs give identical output hashes.",
  G4: "Checks that every number the engineering assistant states comes from a tool over the stored run, on the suggested questions and on adversarial prompts (injections, requests for guarantees or certification), and that the validator rejects invented numbers.",
};

function Evidence({ gate }: { gate: Gates["gates"][number] }) {
  const rows = gate.evidence.map((e, i) => ({ i, ...e }));
  const keys = Array.from(new Set(gate.evidence.flatMap((e) => Object.keys(e))));
  return (
    <Table minWidth={480} rows={rows} rowKey={(r) => String(r.i)} caption={`${gate.id} evidence`}
      columns={keys.map((k) => ({ key: k, header: k.replace(/_/g, " "), mono: true, cell: (r: Record<string, unknown>) => String(r[k] ?? "–") }))} />
  );
}

export default function ValidationPage() {
  const gates = useData("gates", api.gates);
  const g = gates.data;
  const g1 = g?.gates.find((x) => x.id === "G1");
  return (
    <div className="flex flex-col gap-6">
      <PageHeader eyebrow="Gates G1–G4" title="Validation status">
        Statuses are computed by <code className="font-mono text-xs">backend/engine/gates.py</code> from committed evidence and exported with the demo data. Nothing here is typed in by hand.
      </PageHeader>
      {gates.error ? <ErrorState message={gates.error} /> : !g ? <Skeleton label="Loading gate snapshot" /> : (
        <>
          {g1?.status !== "passed" && (
            <div role="note" className="border-l-4 border-failed bg-paper-2 p-4">
              <p className="font-display text-lg font-semibold">Not yet independently validated.</p>
              <p className="mt-1 text-sm text-ink-2">
                G1 is {g1?.status}. Until it passes, G2 and G3 show that the code does what it is designed to do on fixtures, not that its
                physics matches real buildings. Treat absolute values as uncertain and compare packages with each other.
              </p>
            </div>
          )}
          <div className="grid gap-4">
            {g.gates.map((gate) => (
              <Card key={gate.id} eyebrow={gate.id} title={gate.name} actions={<StatusBadge status={gate.status} />}>
                <p className="text-sm">{gate.summary}</p>
                <p className="mt-1 text-sm text-ink-2">{MEANING[gate.id]}</p>
                {gate.qualifier && <p className="mt-2 border-l-2 border-partial pl-2 text-xs text-ink-2">{gate.qualifier}</p>}
                <div className="mt-3"><Evidence gate={gate} /></div>
              </Card>
            ))}
          </div>
          <div className="grid gap-4 md:grid-cols-2">
            <Card eyebrow="Snapshot" title="Where these statuses come from">
              <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 font-mono text-xs">
                <dt className="text-concrete-600">commit</dt><dd>{g.snapshot.commit}{g.snapshot.dirty ? " (uncommitted changes)" : ""}</dd>
                <dt className="text-concrete-600">evaluated_at</dt><dd>{g.snapshot.evaluated_at}</dd>
                <dt className="text-concrete-600">source</dt><dd>{g.snapshot.source}</dd>
                <dt className="text-concrete-600">catalog</dt><dd>{g.catalog_version}</dd>
              </dl>
            </Card>
            <Card eyebrow="Engines" title="Versions under test">
              <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 font-mono text-xs">
                {Object.entries(g.engine_versions).map(([k, v]) => [<dt key={`${k}k`} className="text-concrete-600">{k}</dt>, <dd key={`${k}v`}>{v}</dd>])}
              </dl>
              <p className="mt-2 text-xs text-ink-2">CI fails when engine versions change without re-exported runs and gates.</p>
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
