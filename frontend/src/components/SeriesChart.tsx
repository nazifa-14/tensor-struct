"use client";
import type { Viz } from "@/lib/api";
import { hourLabel, num } from "@/lib/format";

const W = 960, H = 260, M = { l: 44, r: 12, t: 12, b: 28 };

export function SeriesChart({ viz, baselineId, selectedId, hour, onHour }: {
  viz: Viz;
  baselineId: string;
  selectedId: string;
  hour: number;
  onHour: (h: number) => void;
}) {
  const s = viz.series;
  const n = s.t_out.length;
  const lines = [
    { key: "out", label: "Outdoor air", data: s.t_out, color: "var(--color-concrete-400)", dash: "" },
    s.comfort_upper && { key: "lim", label: "ASHRAE 55 80% upper limit", data: s.comfort_upper, color: "var(--color-pass)", dash: "6 4" },
    { key: "base", label: `Indoor, baseline ${baselineId}`, data: s.zone_t[baselineId], color: "var(--color-ink-2)", dash: "2 2" },
    selectedId !== baselineId && { key: "sel", label: `Indoor, package ${selectedId}`, data: s.zone_t[selectedId], color: "var(--color-accent)", dash: "" },
  ].filter((l): l is { key: string; label: string; data: number[]; color: string; dash: string } => Boolean(l && l.data));
  const all = lines.flatMap((l) => l.data);
  const lo = Math.floor(Math.min(...all)), hi = Math.ceil(Math.max(...all));
  const x = (i: number) => M.l + (i / (n - 1)) * (W - M.l - M.r);
  const y = (v: number) => H - M.b - ((v - lo) / (hi - lo || 1)) * (H - M.t - M.b);
  const yTicks = Array.from({ length: 5 }, (_, i) => lo + ((hi - lo) * i) / 4);

  return (
    <figure>
      <ul className="mb-2 flex flex-wrap gap-x-4 gap-y-1 font-mono text-[11px] text-ink-2">
        {lines.map((l) => (
          <li key={l.key} className="flex items-center gap-1">
            <svg width="22" height="8" aria-hidden><line x1="0" x2="22" y1="4" y2="4" stroke={l.color} strokeWidth="2" strokeDasharray={l.dash} /></svg>
            {l.label}
          </li>
        ))}
      </ul>
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full cursor-crosshair" role="img"
        aria-label={`Hourly temperatures in degrees Celsius over ${Math.round(n / 24)} synthetic days. Selected hour: ${hourLabel(s.start_doy, s.start_hour + hour)}.`}
        onClick={(e) => {
          const r = e.currentTarget.getBoundingClientRect();
          const px = ((e.clientX - r.left) / r.width) * W;
          onHour(Math.max(0, Math.min(n - 1, Math.round(((px - M.l) / (W - M.l - M.r)) * (n - 1)))));
        }}>
        {yTicks.map((t) => (
          <g key={t}>
            <line x1={M.l} x2={W - M.r} y1={y(t)} y2={y(t)} stroke="var(--color-concrete-200)" />
            <text x={M.l - 6} y={y(t) + 4} textAnchor="end" className="fill-concrete-600 font-mono text-[11px]">{num(t)}°</text>
          </g>
        ))}
        {Array.from({ length: Math.floor((n - 1) / 168) + 1 }, (_, w) => w * 168).map((i) => (
          <text key={i} x={x(i)} y={H - 8} textAnchor="middle" className="fill-concrete-600 font-mono text-[11px]">
            {hourLabel(s.start_doy, s.start_hour + i).split(",")[0]}
          </text>
        ))}
        {lines.map((l) => (
          <polyline key={l.key} fill="none" stroke={l.color} strokeWidth={l.key === "sel" ? 1.6 : 1} strokeDasharray={l.dash}
            points={l.data.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(" ")} />
        ))}
        <line x1={x(hour)} x2={x(hour)} y1={M.t} y2={H - M.b} stroke="var(--color-ink)" />
      </svg>
    </figure>
  );
}
