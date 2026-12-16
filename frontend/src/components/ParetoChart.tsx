"use client";
import type { Package, Report } from "@/lib/api";
import { bdt, num } from "@/lib/format";

const W = 640, H = 380, M = { l: 64, r: 16, t: 16, b: 48 };

function ticks(max: number, n = 4) {
  const step = Math.pow(10, Math.floor(Math.log10(max / n)));
  const nice = [1, 2, 2.5, 5, 10].map((m) => m * step).find((s) => max / s <= n + 1) ?? step * 10;
  return Array.from({ length: Math.floor(max / nice) + 1 }, (_, i) => i * nice);
}

export function ParetoChart({ report, selectedId, onSelect, compact = false }: {
  report: Report;
  selectedId?: string | null;
  onSelect?: (id: string) => void;
  compact?: boolean;
}) {
  const pkgs = report.packages;
  const maxX = Math.max(...pkgs.map((p) => p.cost_bdt.high)) * 1.05 || 1;
  const maxY = Math.max(...pkgs.map((p) => p.uncertainty?.p90 ?? p.objective)) * 1.08 || 1;
  const x = (v: number) => M.l + (v / maxX) * (W - M.l - M.r);
  const y = (v: number) => H - M.b - (v / maxY) * (H - M.t - M.b);
  const mid = (p: Package) => (p.cost_bdt.low + p.cost_bdt.high) / 2;
  const front = pkgs.filter((p) => p.pareto).sort((a, b) => mid(a) - mid(b));
  const unit = report.objective.unit;
  const labels = Object.fromEntries(report.catalog.items.map((i) => [i.id, i.label]));
  const describe = (p: Package) =>
    `${p.id}: ${p.interventions.map((i) => labels[i] ?? i).join(", ") || "baseline, no interventions"}; ${bdt(p.cost_bdt.low, p.cost_bdt.high)}; ${num(p.objective)} ${unit}`;

  return (
    <figure>
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img"
        aria-label={`Cost versus ${report.objective.label}. ${front.length} of ${pkgs.length} packages are on the Pareto front.`}>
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
        <text x={(W + M.l) / 2} y={H - 8} textAnchor="middle" className="fill-ink-2 font-mono text-[11px]">
          Cost, BDT (placeholder ranges, midpoint)
        </text>
        <text transform={`translate(14 ${(H - M.b) / 2}) rotate(-90)`} textAnchor="middle" className="fill-ink-2 font-mono text-[11px]">
          {report.objective.label} ({unit})
        </text>

        <polyline points={front.map((p) => `${x(mid(p))},${y(p.objective)}`).join(" ")} fill="none"
          stroke="var(--color-accent)" strokeDasharray="4 3" />

        {pkgs.filter((p) => !p.pareto).map((p) => (
          <circle key={p.id} cx={x(mid(p))} cy={y(p.objective)} r={3} fill="var(--color-concrete-400)">
            <title>{describe(p)} (not on the front)</title>
          </circle>
        ))}

        {front.map((p) => {
          const sel = p.id === selectedId;
          return (
            <g key={p.id} tabIndex={onSelect ? 0 : undefined} role={onSelect ? "button" : undefined}
              aria-label={onSelect ? `Select ${describe(p)}` : undefined} aria-pressed={onSelect ? sel : undefined}
              className={onSelect ? "cursor-pointer outline-none" : ""}
              onClick={() => onSelect?.(p.id)}
              onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), onSelect?.(p.id))}>
              <title>{describe(p)}</title>
              <line x1={x(p.cost_bdt.low)} x2={x(p.cost_bdt.high)} y1={y(p.objective)} y2={y(p.objective)}
                stroke="var(--color-accent)" strokeOpacity={0.35} strokeWidth={2} />
              {p.uncertainty && (
                <line x1={x(mid(p))} x2={x(mid(p))} y1={y(p.uncertainty.p10)} y2={y(p.uncertainty.p90)}
                  stroke="var(--color-steel)" strokeWidth={2} />
              )}
              <circle cx={x(mid(p))} cy={y(p.objective)} r={14} fill="transparent" />
              <rect x={x(mid(p)) - 5} y={y(p.objective) - 5} width={10} height={10}
                fill={sel ? "var(--color-accent)" : "var(--color-paper)"} stroke="var(--color-accent)" strokeWidth={2} />
              {sel && <circle cx={x(mid(p))} cy={y(p.objective)} r={11} fill="none" stroke="var(--color-ink)" />}
              {!compact && (
                <text x={x(mid(p)) + 9} y={y(p.objective) - 8} className="fill-ink-2 font-mono text-[10px]">{p.id}</text>
              )}
            </g>
          );
        })}
      </svg>
      {!compact && (
        <figcaption className="mt-2 flex flex-wrap gap-x-4 gap-y-1 font-mono text-[11px] text-ink-2">
          <span><span className="text-accent">■</span> Pareto package (select one)</span>
          <span><span className="text-concrete-400">●</span> dominated package</span>
          <span><span className="text-accent opacity-40">━</span> cost range</span>
          <span><span className="text-steel">┃</span> P10–P90 uncertainty</span>
        </figcaption>
      )}
    </figure>
  );
}
