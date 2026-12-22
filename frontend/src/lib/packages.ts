import type { Package, Report } from "./api";

export const labelsOf = (report: Report) => Object.fromEntries(report.catalog.items.map((i) => [i.id, i.label]));

/** Option text for a package picker. */
export function packageOption(report: Report, p: Package) {
  const labels = labelsOf(report);
  const what = p.interventions.length ? p.interventions.map((i) => labels[i] ?? i).join(" + ") : "Baseline";
  return `${p.id}${p.pareto ? " ■" : ""} · ${what}`;
}
