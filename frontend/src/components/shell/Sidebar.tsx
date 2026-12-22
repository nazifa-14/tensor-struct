"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { api, useData } from "@/lib/api";
import { isActive, NAV } from "@/lib/site";
import { DataModeChip, GateChip } from "./StatusChips";

const GROUPS = [
  ["workspace", "Workspace"],
  ["evidence", "Evidence"],
] as const;

/** App-shell side rail: workspace sections, data mode, gate summary, recent runs. */
export function Sidebar() {
  const path = usePathname();
  const runs = useData("runs", api.runs);
  return (
    <aside className="no-print sticky top-16 hidden h-[calc(100dvh-4rem)] w-56 shrink-0 flex-col gap-6 overflow-y-auto border-r border-concrete-200 py-6 pr-4 lg:flex" aria-label="Workspace">
      {GROUPS.map(([g, label]) => (
        <div key={g}>
          <p className="px-3 font-mono text-[10px] uppercase tracking-widest text-concrete-600">{label}</p>
          <ul className="mt-1">
            {NAV.filter((n) => n.group === g).map((n) => (
              <li key={n.href}>
                <Link href={n.href} aria-current={isActive(path, n.href) ? "page" : undefined}
                  className={`block border-l-2 px-3 py-1.5 text-sm ${isActive(path, n.href) ? "border-accent text-ink" : "border-transparent text-ink-2 hover:text-ink"}`}>
                  {n.label}
                </Link>
              </li>
            ))}
          </ul>
        </div>
      ))}
      <div className="flex flex-col items-start gap-2 px-3">
        <DataModeChip />
        <GateChip />
      </div>
      <div>
        <p className="px-3 font-mono text-[10px] uppercase tracking-widest text-concrete-600">Stored runs</p>
        <ul className="mt-1">
          {(runs.data ?? []).map((r) => (
            <li key={r.run_id}>
              <Link href={`/runs/${r.run_id}`} aria-current={path === `/runs/${r.run_id}` ? "page" : undefined}
                className={`block px-3 py-1.5 text-xs ${path === `/runs/${r.run_id}` ? "text-ink" : "text-ink-2 hover:text-ink"}`}>
                <span className="block truncate">{r.name}</span>
                <span className="font-mono text-[10px] text-concrete-600">{r.run_id}</span>
              </Link>
            </li>
          ))}
        </ul>
      </div>
    </aside>
  );
}
