"use client";
import { Fragment } from "react";
import { GatePanel } from "@/components/GatePanel";
import { ErrorState, Skeleton, Section } from "@/components/ui/primitives";
import { api, useData } from "@/lib/api";

export default function ValidationPage() {
  const gates = useData("gates", api.gates);
  const g = gates.data;
  const g1 = g?.gates.find((x) => x.id === "G1");
  return (
    <Section eyebrow="Gates G1–G4" title="Validation status">
      {gates.error ? <ErrorState message={gates.error} /> : !g ? <Skeleton label="Skeleton gate snapshot" /> : (
        <div className="flex flex-col gap-6">
          {g1?.status !== "passed" && (
            <div role="note" className="border-l-4 border-failed bg-paper-2 p-4">
              <p className="font-display text-lg font-semibold">Not yet independently validated.</p>
              <p className="mt-1 text-sm text-ink-2">
                G1 compares the thermal model with EnergyPlus on published ASHRAE 140 cases. Until it passes, G2 and G3
                only show that the code does what it is designed to do, not that the physics matches real buildings.
              </p>
            </div>
          )}
          <GatePanel gates={g} detailed />
          <div className="grid gap-4 md:grid-cols-2">
            <div className="border border-concrete-200 p-4">
              <h3 className="font-display font-semibold">Snapshot</h3>
              <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 font-mono text-xs">
                <dt className="text-concrete-600">commit</dt><dd>{g.snapshot.commit}{g.snapshot.dirty ? " (uncommitted changes)" : ""}</dd>
                <dt className="text-concrete-600">evaluated_at</dt><dd>{g.snapshot.evaluated_at}</dd>
                <dt className="text-concrete-600">source</dt><dd>{g.snapshot.source}</dd>
                <dt className="text-concrete-600">catalog</dt><dd>{g.catalog_version}</dd>
              </dl>
            </div>
            <div className="border border-concrete-200 p-4">
              <h3 className="font-display font-semibold">Engine versions</h3>
              <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 font-mono text-xs">
                {Object.entries(g.engine_versions).map(([k, v]) => (
                  <Fragment key={k}><dt className="text-concrete-600">{k}</dt><dd>{v}</dd></Fragment>
                ))}
              </dl>
            </div>
          </div>
          <p className="text-xs text-ink-2">
            Gate statuses are computed by <code>backend/engine/gates.py</code> when data is exported; this page shows that
            snapshot and nothing is typed in by hand.
          </p>
        </div>
      )}
    </Section>
  );
}
