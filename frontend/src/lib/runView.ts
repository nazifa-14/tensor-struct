import type { Report, Viz } from "./api";
import { hourLabel } from "./format";

/** Cheapest Pareto package after the baseline, i.e. the first real step along the front. */
export function defaultPackage(report: Report) {
  const front = report.packages.filter((p) => p.pareto && p.id !== report.baseline_id)
    .sort((a, b) => a.cost_bdt.likely - b.cost_bdt.likely);
  return front[0]?.id ?? report.baseline_id;
}

/** Index (within the stored focus window) of the hottest indoor hour for a package. */
export function hottestHour(viz: Viz, id: string) {
  const s = viz.series.zone_t[id] ?? [];
  return s.reduce((best, v, i) => (v > s[best] ? i : best), 0);
}

export function tempRange(viz: Viz): [number, number] {
  const all = Object.values(viz.series.zone_t).flat();
  return [Math.floor(Math.min(...all)), Math.ceil(Math.max(...all))];
}

/** Calendar label for an index within the focus window. */
export const labelAt = (viz: Viz, i: number) => hourLabel(viz.series.start_doy, viz.series.start_hour + i);
