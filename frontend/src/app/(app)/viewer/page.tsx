"use client";
import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { BuildingViewer, HeatLegend } from "@/components/three/BuildingViewer";
import { Tabs } from "@/components/ui/interactive";
import { ButtonLink, EmptyState, ErrorState, PageHeader, Skeleton } from "@/components/ui/primitives";
import { api, useData, type Report, type Viz } from "@/lib/api";
import { num } from "@/lib/format";
import { packageOption } from "@/lib/packages";
import { defaultPackage, hottestHour, labelAt, tempRange } from "@/lib/runView";
import { modelFor, sunFor } from "@/lib/vizModel";

export default function ViewerPage() {
  return <Suspense fallback={<Skeleton className="h-[70vh]" />}><ViewerInner /></Suspense>;
}

function ViewerInner() {
  const params = useSearchParams();
  const runs = useData("runs", api.runs);
  const [runId, setRunId] = useState<string | null>(params.get("run"));
  const id = runId ?? runs.data?.[0]?.run_id ?? null;
  const report = useData(id && `run:${id}`, () => api.run(id!));
  const viz = useData(id && `viz:${id}`, () => api.viz(id!));

  return (
    <div className="flex flex-col gap-4">
      <PageHeader eyebrow="3D viewer" title="Inspect a stored run in 3D"
        actions={id && <ButtonLink href={`/runs/${id}`} size="sm">Open findings</ButtonLink>}>
        Solid and X-ray views, section cut, sun position and zone temperature for any package. Colours come only from the stored hourly series.
      </PageHeader>
      {runs.error ? <ErrorState message={runs.error} /> : runs.data?.length === 0 ? (
        <EmptyState title="No stored runs" action={<ButtonLink href="/analyze" variant="primary">Start an analysis</ButtonLink>} />
      ) : (
        <label className="flex flex-col gap-1 font-mono text-xs text-ink-2 sm:max-w-md">
          Run
          <select value={id ?? ""} onChange={(e) => setRunId(e.target.value)} className="w-full border border-concrete-400 bg-paper px-2 py-1.5 text-sm text-ink">
            {(runs.data ?? []).map((r) => <option key={r.run_id} value={r.run_id}>{r.name} · {r.run_id}</option>)}
          </select>
        </label>
      )}
      {report.error || viz.error ? <ErrorState message={report.error ?? viz.error ?? ""} />
        : report.data && viz.data ? <ViewerBody key={report.data.run_id} report={report.data} viz={viz.data} initialPkg={params.get("pkg")} />
        : id && <Skeleton className="h-[70vh]" label="Loading model" />}
    </div>
  );
}

function ViewerBody({ report, viz, initialPkg }: { report: Report; viz: Viz; initialPkg: string | null }) {
  const [pkg, setPkg] = useState(initialPkg && viz.packages[initialPkg] ? initialPkg : defaultPackage(report));
  const [hour, setHour] = useState(() => hottestHour(viz, report.baseline_id));
  const [mode, setMode] = useState<"single" | "split">("single");
  const [overlay, setOverlay] = useState(true);
  const t = viz.series.zone_t[pkg];
  const h = overlay ? hour : null;
  const models = mode === "split" && pkg !== report.baseline_id
    ? [modelFor(viz, report.baseline_id, h, `Before · ${report.baseline_id}`), modelFor(viz, pkg, h, `After · ${pkg}`)]
    : [modelFor(viz, pkg, h)];
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-end gap-4">
        <label className="flex w-full min-w-0 flex-col gap-1 font-mono text-xs text-ink-2 sm:w-auto">
          Package
          <select value={pkg} onChange={(e) => setPkg(e.target.value)} className="w-full max-w-[420px] border border-concrete-400 bg-paper px-2 py-1.5 text-sm text-ink">
            {report.packages.map((p) => <option key={p.id} value={p.id}>{packageOption(report, p)}</option>)}
          </select>
        </label>
        <Tabs label="View mode" value={mode} onChange={setMode} tabs={[{ id: "single", label: "Single" }, { id: "split", label: "Before / after" }]} />
        <label className="flex items-center gap-1 text-xs"><input type="checkbox" checked={overlay} onChange={(e) => setOverlay(e.target.checked)} /> Heat overlay</label>
      </div>
      <BuildingViewer className="h-[64vh] min-h-[360px]" label={`3D viewer, run ${report.run_id}, package ${pkg}`} models={models}
        sun={overlay ? sunFor(viz, hour) : null}
        legend={overlay && t ? <HeatLegend range={tempRange(viz)} runId={report.run_id} value={t[hour]} /> : undefined}
        caption={<>{viz.geometry.label} · run {report.run_id} · {pkg} · {labelAt(viz, hour)} · scenario_not_forecast</>} />
      {overlay && (
        <label className="flex flex-col gap-1 font-mono text-xs text-ink-2">
          {labelAt(viz, hour)} · outdoor {num(viz.series.t_out[hour], 1)} °C · indoor {t ? `${num(t[hour], 1)} °C (simulated)` : "series not stored for this package"}
          <input type="range" min={0} max={viz.series.hours - 1} value={hour} onChange={(e) => setHour(Number(e.target.value))}
            className="accent-[var(--color-accent)]" aria-label="Hour within the stored hottest two-week window" />
        </label>
      )}
    </div>
  );
}
