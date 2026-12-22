"use client";
import Link from "next/link";
import { GateChip } from "@/components/shell/StatusChips";
import { Button, ButtonLink } from "@/components/ui/primitives";
import type { Report } from "@/lib/api";

export function downloadJson(report: Report) {
  const blob = new Blob([JSON.stringify(report, null, 2)], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `tensor-struct-run-${report.run_id}.json`;
  a.click();
  URL.revokeObjectURL(a.href);
}

export function Provenance({ report, actions = true }: { report: Report; actions?: boolean }) {
  return (
    <section aria-label="Provenance" className="blueprint border border-concrete-200 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="font-mono text-xs uppercase tracking-widest text-accent">Provenance</p>
        <GateChip />
      </div>
      <dl className="mt-2 grid gap-x-6 gap-y-1 font-mono text-xs sm:grid-cols-[auto_1fr]">
        <dt className="text-concrete-600">run_id</dt><dd>{report.run_id}</dd>
        <dt className="text-concrete-600">input_sha256</dt><dd className="break-all">{report.input_sha256}</dd>
        <dt className="text-concrete-600">output_sha256</dt><dd className="break-all">{report.output_sha256}</dd>
        {report.geometry_sha256 && <><dt className="text-concrete-600">geometry_sha256</dt><dd className="break-all">{report.geometry_sha256}</dd></>}
        <dt className="text-concrete-600">engines</dt><dd>{Object.values(report.engine_versions).join(" · ")}</dd>
        <dt className="text-concrete-600">catalog</dt><dd>{report.catalog_version}</dd>
        <dt className="text-concrete-600">scenario</dt><dd>{report.scenario.tag} · scenario_not_forecast</dd>
        <dt className="text-concrete-600">created_at</dt><dd>{report.created_at}</dd>
      </dl>
      {actions && (
        <div className="no-print mt-3 flex flex-wrap gap-2">
          <Button size="sm" onClick={() => downloadJson(report)}>Download JSON</Button>
          <ButtonLink size="sm" href={`/reports/${report.run_id}`}>Printable report</ButtonLink>
          <Link href="/validation" className="self-center text-xs underline">What the gates mean</Link>
        </div>
      )}
    </section>
  );
}
