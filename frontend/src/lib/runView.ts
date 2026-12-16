import type { Report, Viz } from "./api";

/** Cheapest Pareto package after the baseline, i.e. the first real step along the front. */
export function defaultPackage(report: Report) {
  const mid = (p: Report["packages"][number]) => p.cost_bdt.low + p.cost_bdt.high;
  const front = report.packages.filter((p) => p.pareto && p.id !== report.baseline_id).sort((a, b) => mid(a) - mid(b));
  return front[0]?.id ?? report.baseline_id;
}

export function hottestHour(viz: Viz, id: string) {
  const s = viz.series.t_in[id] ?? [];
  return s.reduce((best, v, i) => (v > s[best] ? i : best), 0);
}

export function tempRange(viz: Viz): [number, number] {
  const all = Object.values(viz.series.t_in).flat();
  return [Math.floor(Math.min(...all)), Math.ceil(Math.max(...all))];
}

export function sunAt(viz: Viz, hour: number) {
  return { alt: viz.sun.alt_deg[hour], az: viz.sun.az_deg[hour] };
}
