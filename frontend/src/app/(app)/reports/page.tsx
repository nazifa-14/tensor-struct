"use client";
import Link from "next/link";
import { Table } from "@/components/ui/Table";
import { ButtonLink, EmptyState, ErrorState, PageHeader, Skeleton } from "@/components/ui/primitives";
import { api, useData } from "@/lib/api";
import { modeLabel } from "@/lib/format";

export default function ReportsPage() {
  const runs = useData("runs", api.runs);
  return (
    <div className="flex flex-col gap-5">
      <PageHeader eyebrow="Reports" title="Engineering reports">
        One printable report per stored run: assumptions, limitations, uncertainty and gate status included. Print to PDF from the report page, or download the JSON.
      </PageHeader>
      {runs.error ? <ErrorState message={runs.error} /> : !runs.data ? <Skeleton /> : runs.data.length === 0 ? (
        <EmptyState title="No stored runs yet" action={<ButtonLink href="/analyze" variant="primary">Start an analysis</ButtonLink>} />
      ) : (
        <Table rows={runs.data} rowKey={(r) => r.run_id} caption="Reports by run" columns={[
          { key: "name", header: "Run", cell: (r) => <Link className="underline" href={`/reports/${r.run_id}`}>{r.name}</Link> },
          { key: "mode", header: "Mode", cell: (r) => modeLabel(r.mode) },
          { key: "id", header: "run_id", cell: (r) => r.run_id, mono: true },
          { key: "at", header: "Created", cell: (r) => r.created_at, mono: true },
        ]} />
      )}
    </div>
  );
}
