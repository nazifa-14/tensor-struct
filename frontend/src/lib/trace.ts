// Pure helpers for the assisted plan tracer. Tracing happens in image pixels; the proposal is in metres.
import { SCHEMA, type Opening, type Proposal } from "./geometry.ts";

export type Px = [number, number];

export interface TraceState {
  outline: Px[];
  closed: boolean;
  rooms: { name: string; polygon: Px[] }[];
  windows: Opening[];
  doors: Opening[];
}

export interface Calibration {
  pxPerM: number;
  originPx: Px;
  northDeg: number;
  floors: number;
  floorHeight: number;
}

export const EMPTY_TRACE: TraceState = { outline: [], closed: false, rooms: [], windows: [], doors: [] };

const r2 = (v: number) => Math.round(v * 100) / 100;

export const toM = (p: Px, c: Calibration): [number, number] => [r2((p[0] - c.originPx[0]) / c.pxPerM), r2((p[1] - c.originPx[1]) / c.pxPerM)];
export const toPx = (m: [number, number], c: Calibration): Px => [c.originPx[0] + m[0] * c.pxPerM, c.originPx[1] + m[1] * c.pxPerM];

/** Scale from two clicked points and the real distance between them. */
export function scaleFrom(p1: Px, p2: Px, metres: number) {
  const d = Math.hypot(p2[0] - p1[0], p2[1] - p1[1]);
  return d > 0 && metres > 0 ? d / metres : null;
}

export function toProposal(t: TraceState, c: Calibration, source: Proposal["source"]): Proposal {
  return {
    schema_version: SCHEMA,
    units: "m",
    north_deg: c.northDeg,
    floors: c.floors,
    floor_height_m: c.floorHeight,
    outline: t.outline.map((p) => toM(p, c)),
    rooms: t.rooms.map((r) => ({ name: r.name, polygon: r.polygon.map((p) => toM(p, c)) })),
    windows: t.windows,
    doors: t.doors,
    source,
  };
}

/** Inverse of toProposal, used to load the sample plan onto its drawing. */
export function fromProposal(p: Proposal, c: Calibration): TraceState {
  return {
    outline: p.outline.map((m) => toPx(m, c)),
    closed: p.outline.length >= 3,
    rooms: p.rooms.map((r) => ({ name: r.name, polygon: r.polygon.map((m) => toPx(m, c)) })),
    windows: p.windows,
    doors: p.doors,
  };
}

export function edgeLengthM(t: TraceState, c: Calibration, edge: number) {
  const a = t.outline[edge], b = t.outline[(edge + 1) % t.outline.length];
  return Math.hypot(b[0] - a[0], b[1] - a[1]) / c.pxPerM;
}

/** Closest outline edge to a point, with the position along it (0..1) and the distance in pixels. */
export function nearestEdge(outline: Px[], p: Px) {
  let best = { edge: -1, t: 0, dist: Infinity };
  outline.forEach((a, i) => {
    const b = outline[(i + 1) % outline.length];
    const dx = b[0] - a[0], dy = b[1] - a[1];
    const len2 = dx * dx + dy * dy || 1;
    const t = Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / len2));
    const dist = Math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy));
    if (dist < best.dist) best = { edge: i, t, dist };
  });
  return best;
}

/** Snap to an existing vertex within tol, else to horizontal/vertical from the previous point. */
export function snapPoint(p: Px, prev: Px | undefined, vertices: Px[], tol: number, axis: boolean): Px {
  const v = vertices.find((q) => Math.hypot(q[0] - p[0], q[1] - p[1]) <= tol);
  if (v) return v;
  if (axis && prev) {
    const dx = Math.abs(p[0] - prev[0]), dy = Math.abs(p[1] - prev[1]);
    if (dy < dx * 0.09) return [p[0], prev[1]];
    if (dx < dy * 0.09) return [prev[0], p[1]];
  }
  return p;
}

/** Keep an opening of width w centred at c inside an edge of length L (0.1 m clearance at each end). */
export function fitOpening(L: number, c: number, w: number) {
  const width = Math.min(w, Math.max(0.3, L - 0.2));
  return { offset_m: r2(Math.min(L - 0.1 - width / 2, Math.max(0.1 + width / 2, c))), width_m: r2(width) };
}

/** Drop openings whose edge no longer exists after the outline changes. */
export function pruneOpenings(t: TraceState): TraceState {
  const n = t.outline.length;
  return { ...t, windows: t.windows.filter((w) => w.edge < n), doors: t.doors.filter((d) => d.edge < n) };
}

/** Deep equality on the JSON form (used to detect an unmodified sample plan). */
export const sameJson = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

/**
 * Rectangle plan from dimensions, for users without a drawing: windows in ~2.4 m bays per facade sized to
 * reach the requested window-to-wall ratio. Facades are N, E, S, W before the north rotation.
 */
export function rectanglePlan(width: number, depth: number, floorHeight: number, wwr: Record<"N" | "E" | "S" | "W", number>) {
  const outline: [number, number][] = [[0, 0], [width, 0], [width, depth], [0, depth]];
  const windows: Opening[] = [];
  (["N", "E", "S", "W"] as const).forEach((f, edge) => {
    const L = f === "N" || f === "S" ? width : depth;
    const target = wwr[f] * L * floorHeight;
    if (target <= 0) return;
    const n = Math.max(1, Math.round(L / 2.4));
    const bay = L / n;
    let w = Math.min(0.8 * bay, target / (n * 1.5));
    let h = target / (n * w);
    const hMax = floorHeight - 0.95; // default sill 0.9 m plus 0.05 m head clearance
    if (h > hMax) { h = hMax; w = Math.min(0.8 * bay, target / (n * h)); }
    if (w < 0.3) return;
    for (let i = 0; i < n; i++) windows.push({ edge, offset_m: r2(bay * (i + 0.5)), width_m: r2(w), height_m: r2(h), sill_m: 0.9 });
  });
  return { outline, windows };
}

/** Grid-paper underlay (SVG data URL) for plans entered as dimensions. */
export function gridPaper(widthPx: number, heightPx: number, pxPerM: number) {
  const lines: string[] = [];
  for (let x = 0; x <= widthPx; x += pxPerM) lines.push(`<path d="M${x} 0V${heightPx}" stroke="#e3ddd1" stroke-width="${x % (pxPerM * 5) ? 1 : 2}"/>`);
  for (let y = 0; y <= heightPx; y += pxPerM) lines.push(`<path d="M0 ${y}H${widthPx}" stroke="#e3ddd1" stroke-width="${y % (pxPerM * 5) ? 1 : 2}"/>`);
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${widthPx}" height="${heightPx}"><rect width="100%" height="100%" fill="#fbfaf7"/>${lines.join("")}</svg>`;
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
}
