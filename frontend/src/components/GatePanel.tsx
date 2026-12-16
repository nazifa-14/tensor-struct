import type { Gates } from "@/lib/api";
import { StatusBadge } from "./ui";

export function GatePanel({ gates, detailed = false }: { gates: Gates; detailed?: boolean }) {
  return (
    <div className="grid gap-px border border-concrete-200 bg-concrete-200 sm:grid-cols-2">
      {gates.gates.map((g) => (
        <article key={g.id} className="flex flex-col gap-2 bg-paper p-4">
          <div className="flex items-start justify-between gap-3">
            <h3 className="font-display font-semibold">
              <span className="mr-2 font-mono text-accent">{g.id}</span>
              {g.name}
            </h3>
            <StatusBadge status={g.status} />
          </div>
          <p className="text-sm text-ink-2">{g.summary}</p>
          {g.qualifier && <p className="border-l-2 border-partial pl-2 text-xs text-ink-2">{g.qualifier}</p>}
          {detailed && (
            <ul className="mt-1 space-y-1 font-mono text-xs text-ink-2">
              {g.evidence.map((e, i) => (
                <li key={i} className="border-t border-concrete-200 pt-1">
                  {Object.entries(e).map(([k, v]) => (
                    <span key={k} className="mr-3 inline-block">
                      <span className="text-concrete-600">{k}:</span> {String(v)}
                    </span>
                  ))}
                </li>
              ))}
            </ul>
          )}
        </article>
      ))}
    </div>
  );
}

export function gateSummary(gates: Gates) {
  const count = (s: string) => gates.gates.filter((g) => g.status === s).length;
  const parts = [["passed", count("passed")], ["partial", count("partial")], ["pending", count("pending")], ["failed", count("failed")]];
  return parts.filter(([, n]) => n).map(([s, n]) => `${n} ${s}`).join(" · ");
}
