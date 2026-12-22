"use client";
import { StatusChip } from "@/components/ui/primitives";
import { api, DEMO_MODE, useData, type Gates } from "@/lib/api";

export function gateSummary(gates: Gates) {
  const order = ["passed", "partial", "pending", "unverified", "failed"] as const;
  return order
    .map((s) => [s, gates.gates.filter((g) => g.status === s).length] as const)
    .filter(([, n]) => n)
    .map(([s, n]) => `${n} ${s}`)
    .join(" · ");
}

export function DataModeChip() {
  return <StatusChip label={DEMO_MODE ? "Demo" : "Live"} value={DEMO_MODE ? "precomputed runs" : "API"} tone="steel" />;
}

/** Gate summary from the API or exported snapshot; never hard-coded. */
export function GateChip() {
  const gates = useData("gates", api.gates);
  const g1 = gates.data?.gates.find((g) => g.id === "G1");
  return (
    <StatusChip href="/validation" label="Gates" tone={g1?.status === "passed" ? "passed" : "partial"}
      value={gates.data ? gateSummary(gates.data) : gates.error ? "unavailable" : "…"} />
  );
}
