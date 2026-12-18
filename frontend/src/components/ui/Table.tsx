import type { ReactNode } from "react";

export interface Column<T> {
  key: string;
  header: ReactNode;
  cell: (row: T) => ReactNode;
  align?: "left" | "right";
  mono?: boolean;
}

/** Wide tables scroll inside their own container, never the page. */
export function Table<T>({ columns, rows, rowKey, caption, highlight, minWidth = 640 }: {
  columns: Column<T>[];
  rows: T[];
  rowKey: (row: T) => string;
  caption?: string;
  highlight?: (row: T) => boolean;
  minWidth?: number;
}) {
  return (
    <div className="overflow-x-auto border border-concrete-200" tabIndex={0} role="region" aria-label={caption ?? "Table"}>
      <table className="w-full text-left text-sm" style={{ minWidth }}>
        {caption && <caption className="sr-only">{caption}</caption>}
        <thead className="bg-paper-2 font-mono text-[11px] uppercase tracking-wide text-ink-2">
          <tr>
            {columns.map((c) => (
              <th key={c.key} scope="col" className={`px-3 py-2 font-normal ${c.align === "right" ? "text-right" : ""}`}>{c.header}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={rowKey(r)} className={`border-t border-concrete-200 ${highlight?.(r) ? "bg-accent-soft" : ""}`}>
              {columns.map((c) => (
                <td key={c.key} className={`px-3 py-2 align-top ${c.align === "right" ? "text-right" : ""} ${c.mono ? "font-mono text-xs" : ""}`}>
                  {c.cell(r)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
