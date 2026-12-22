"use client";
import { useState } from "react";
import type { Package, Report } from "@/lib/api";
import { bdt, num } from "@/lib/format";

const W = 640, H = 360, M = { l: 60, r: 16, t: 14, b: 46 };

function ticks(max: number, n = 4) {
  const step = Math.pow(10, Math.floor(Math.log10(max / n)));
  const nice = [1, 2, 2.5, 5, 10].map((m) => m * step).find((s) => max / s <= n + 1) ?? step * 10;
  return Array.from({ length: Math.floor(max / nice) + 1 }, (_, i) => i * nice);
}

export function ParetoChart({ report, selectedId, onSelect, compact = false, showDominated = true, budget = null }: {
  report: Report;
  selectedId?: string | null;
  onSelect?: (id: string) => void;
  compact?: boolean;
  showDominated?: boolean;
  /** Likely-cost budget in BDT; packages above it are drawn as out of budget. */
  budget?: number | null;
}) {
  const [hover, setHover] = useState<Package | null>(null);
  const pkgs = report.packages.filter((p) => showDominated || p.pareto || p.id === selectedId);
  const maxX = Math.max(...report.packages.map((p) => p.cost_bdt.high), budget ?? 0) * 1.05 || 1;
  const maxY = Math.max(...report.packages.map((p) => p.uncertainty?.p90 ?? p.objective)) * 1.08 || 1;
  const x = (v: number) => M.l + (v / maxX) * (W - M.l - M.r);
  const y = (v: number) => H - M.b - (v / maxY) * (H - M.t - M.b);
  const front = report.packages.filter((p) => p.pareto).sort((a, b) => a.cost_bdt.likely - b.cost_bdt.likely);
  const unit = report.objective.unit;
  const labels = Object.fromEntries(report.catalog.items.map((i) => [i.id, i.label]));
  const names = (p: Package) => p.interventions.map((i) => labels[i] ?? i).join(", ") || "Baseline, no interventions";
  const over = (p: Package) => budget !== null && p.cost_bdt.likely > budget;
  const pick = (p: Package) => onSelect?.(p.id);

  return (
    <figure className="relative">
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="group"
        aria-label={`Cost versus ${report.objective.label}. ${front.length} of ${report.packages.length} packages are on the Pareto front.`}>
        {ticks(maxY).map((t) => (
          <g key={`y${t}`}>
            <line x1={M.l} x2={W - M.r} y1={y(t)} y2={y(t)} stroke="var(--color-concrete-200)" />
            <text x={M.l - 8} y={y(t) + 4} textAnchor="end" className="fill-concrete-600 font-mono text-[11px]">{num(t)}</text>
          </g>
        ))}
        {ticks(maxX).map((t) => (
          <g key={`x${t}`}>
            <line x1={x(t)} x2={x(t)} y1={H - M.b} y2={H - M.b + 5} stroke="var(--color-ink-2)" />
            <text x={x(t)} y={H - M.b + 18} textAnchor="middle" className="fill-concrete-600 font-mono text-[11px]">{num(t / 1000)}k</text>
          </g>
        ))}
        <line x1={M.l} x2={W - M.r} y1={H - M.b} y2={H - M.b} stroke="var(--color-ink-2)" />
        <text x={(W + M.l) / 2} y={H - 8} textAnchor="middle" className="fill-ink-2 font-mono text-[11px]">Likely cost, BDT (placeholder)</text>
        <text transform={`translate(14 ${(H - M.b) / 2}) rotate(-90)`} textAnchor="middle" className="fill-ink-2 font-mono text-[11px]">
          {report.objective.label} ({unit})
        </text>

        {budget !== null && (
          <g>
            <rect x={x(budget)} y={M.t} width={W - M.r - x(budget)} height={H - M.b - M.t} fill="url(#over-budget)" opacity={0.6} />
            <line x1={x(budget)} x2={x(budget)} y1={M.t} y2={H - M.b} stroke="var(--color-accent)" strokeDasharray="5 3" />
            <text x={x(budget) - 4} y={M.t + 12} textAnchor="end" className="fill-accent font-mono text-[10px]">budget {num(budget / 1000)}k</text>
          </g>
        )}
        <defs>
          <pattern id="over-budget" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
            <line x1="0" y1="0" x2="0" y2="8" stroke="var(--color-concrete-200)" strokeWidth="2" />
          </pattern>
        </defs>

        <polyline points={front.map((p) => `${x(p.cost_bdt.likely)},${y(p.objective)}`).join(" ")} fill="none"
          stroke="var(--color-accent)" strokeDasharray="4 3" />

        {pkgs.map((p) => {
          const sel = p.id === selectedId;
          const cx = x(p.cost_bdt.likely), cy = y(p.objective);
          return (
            <g key={p.id} tabIndex={onSelect ? 0 : undefined} role={onSelect ? "button" : undefined}
              aria-label={onSelect ? `Package ${p.id}: ${names(p)}; ${bdt(p.cost_bdt.low, p.cost_bdt.high, p.cost_bdt.likely)}; ${num(p.objective)} ${unit}${p.pareto ? "; on the Pareto front" : ""}` : undefined}
              aria-pressed={onSelect ? sel : undefined}
              className={`${onSelect ? "cursor-pointer outline-none" : ""} ${over(p) ? "opacity-40" : ""}`}
              onClick={() => pick(p)} onMouseEnter={() => setHover(p)} onMouseLeave={() => setHover(null)}
              onFocus={() => setHover(p)} onBlur={() => setHover(null)}
              onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), pick(p))}>
              <circle cx={cx} cy={cy} r={12} fill="transparent" />
              {p.pareto && (
                <>
                  <line x1={x(p.cost_bdt.low)} x2={x(p.cost_bdt.high)} y1={cy} y2={cy} stroke="var(--color-accent)" strokeOpacity={0.3} strokeWidth={2} />
                  {p.uncertainty && <line x1={cx} x2={cx} y1={y(p.uncertainty.p10)} y2={y(p.uncertainty.p90)} stroke="var(--color-steel)" strokeWidth={2} />}
                  <rect x={cx - 5} y={cy - 5} width={10} height={10} fill={sel ? "var(--color-accent)" : "var(--color-paper)"} stroke="var(--color-accent)" strokeWidth={2} />
                </>
              )}
              {!p.pareto && <circle cx={cx} cy={cy} r={sel ? 5 : 3.5} fill={sel ? "var(--color-ink)" : "var(--color-concrete-400)"} />}
              {sel && <circle cx={cx} cy={cy} r={11} fill="none" stroke="var(--color-ink)" />}
              {!compact && p.pareto && <text x={cx + 9} y={cy - 8} className="fill-ink-2 font-mono text-[10px]">{p.id}</text>}
            </g>
          );
        })}
      </svg>
      {hover && (
        <div className="pointer-events-none absolute z-10 w-60 border border-ink bg-paper p-2 text-xs shadow-sm"
          style={{ left: `${Math.min(70, (x(hover.cost_bdt.likely) / W) * 100)}%`, top: `${(y(hover.objective) / H) * 100}%`, transform: "translate(12px, -50%)" }}>
          <p className="font-mono text-accent">{hover.id}{hover.pareto ? " · Pareto" : ""}{over(hover) ? " · over budget" : ""}</p>
          <p className="mt-0.5">{names(hover)}</p>
          <p className="mt-1 font-mono">{num(hover.objective)} {unit}{hover.uncertainty && ` (P10–P90 ${num(hover.uncertainty.p10)}–${num(hover.uncertainty.p90)})`}</p>
          <p className="font-mono">{bdt(hover.cost_bdt.low, hover.cost_bdt.high, hover.cost_bdt.likely)}</p>
        </div>
      )}
      {!compact && (
        <figcaption className="mt-2 flex flex-wrap gap-x-4 gap-y-1 font-mono text-[11px] text-ink-2">
          <span><span className="text-accent">■</span> Pareto package</span>
          <span><span className="text-concrete-400">●</span> dominated</span>
          <span><span className="text-accent opacity-40">━</span> min–max cost</span>
          <span><span className="text-steel">┃</span> P10–P90</span>
        </figcaption>
      )}
    </figure>
  );
}
