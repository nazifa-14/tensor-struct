import type { ModelInput, ViewerGeometry } from "@/components/three/BuildingViewer";
import type { Viz } from "./api";
import { tempRange } from "./runView";

export function vizGeometry(viz: Viz): ViewerGeometry {
  const g = viz.geometry;
  return {
    footprint: g.footprint,
    floors: g.floors,
    floor_height_m: g.floor_height_m,
    facades: g.facades,
    windows: g.windows,
    wwr: g.wwr,
    rooms: g.rooms,
  };
}

/** Viewer model for one package; the overlay exists only when an hour of the stored series is chosen. */
export function modelFor(viz: Viz, pkgId: string, hour: number | null, label?: string): ModelInput {
  const t = viz.series.zone_t[pkgId];
  const ach = viz.series.ach[pkgId];
  return {
    id: `${viz.run_id}-${pkgId}`,
    label,
    geometry: vizGeometry(viz),
    interventions: viz.packages[pkgId] ?? [],
    overlay: hour === null || !t ? null : { tempC: t[hour], range: tempRange(viz), ach: ach?.[hour] ?? null, achBase: ach ? Math.min(...ach) : 0 },
  };
}

/** Sun position at the chosen hour plus that day's path, from the stored climate series. */
export function sunFor(viz: Viz, hour: number) {
  const day = Math.floor(hour / 24) * 24;
  const path = Array.from({ length: 24 }, (_, h) => ({ alt: viz.sun.alt_deg[day + h], az: viz.sun.az_deg[day + h] })).filter((s) => s.alt !== undefined);
  return { alt: viz.sun.alt_deg[hour], az: viz.sun.az_deg[hour], path };
}
