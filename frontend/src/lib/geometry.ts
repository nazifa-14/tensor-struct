// Mirror of backend/engine/geometry.py for demo mode and the live 3D preview while tracing.
// In live mode the backend's confirm-geometry endpoint is the authority; this only previews.
// Plan coordinates: metres, x right, y down. World: x east, z south (north = -z).

export type Pt = [number, number];
export type Facade = "N" | "E" | "S" | "W";
export const FACADES: Facade[] = ["N", "E", "S", "W"];
export const SCHEMA = "geometry-proposal/1";
export const MAX_WWR = 0.8;
export const DEFAULT_SILL_M = 0.9;

export interface Opening { edge: number; offset_m: number; width_m: number; height_m?: number; sill_m?: number }
export interface Proposal {
  schema_version: typeof SCHEMA;
  units: "m";
  north_deg: number;
  floors: number;
  floor_height_m: number;
  outline: Pt[];
  rooms: { name: string; polygon: Pt[] }[];
  windows: Opening[];
  doors: Opening[];
  source?: { kind?: string; scale_px_per_m?: number; file_sha256?: string };
}

export interface Edge { edge: number; length_m: number; facade: Facade; normal: Pt }

export function signedArea(pts: Pt[]) {
  let a = 0;
  for (let i = 0; i < pts.length; i++) {
    const [x0, y0] = pts[i];
    const [x1, y1] = pts[(i + 1) % pts.length];
    a += x0 * y1 - x1 * y0;
  }
  return a / 2;
}

const cross = (o: Pt, a: Pt, b: Pt) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);

export function isSimple(pts: Pt[]) {
  const n = pts.length;
  for (let i = 0; i < n; i++) {
    for (let j = i + 1; j < n; j++) {
      if (Math.abs(i - j) === 1 || Math.abs(i - j) === n - 1) continue;
      const [p1, p2, q1, q2] = [pts[i], pts[(i + 1) % n], pts[j], pts[(j + 1) % n]];
      if (cross(q1, q2, p1) * cross(q1, q2, p2) < 0 && cross(p1, p2, q1) * cross(p1, p2, q2) < 0) return false;
    }
  }
  return true;
}

export function toWorld(pts: Pt[], northDeg: number): Pt[] {
  const t = (northDeg * Math.PI) / 180;
  const c = Math.cos(t), s = Math.sin(t);
  return pts.map(([x, y]) => [x * c + y * s, -x * s + y * c]);
}

export function facadeOfNormal(nx: number, nz: number): Facade {
  const az = (((Math.atan2(nx, -nz) * 180) / Math.PI) % 360 + 360) % 360;
  return FACADES[Math.floor(((az + 45) % 360) / 90)];
}

export function edges(world: Pt[]): Edge[] {
  const sign = signedArea(world) > 0 ? 1 : -1;
  return world.map((p0, i) => {
    const p1 = world[(i + 1) % world.length];
    const dx = p1[0] - p0[0], dz = p1[1] - p0[1];
    const len = Math.hypot(dx, dz);
    const normal: Pt = sign > 0 ? [dz / len, -dx / len] : [-dz / len, dx / len];
    return { edge: i, length_m: len, normal, facade: facadeOfNormal(normal[0], normal[1]) };
  });
}

export interface Analysis {
  ok: boolean;
  errors: string[];
  world: Pt[];
  edges: Edge[];
  areaM2: number;
  facadeLength: Record<Facade, number>;
  wwr: Record<Facade, number>;
  equivalentRect: [number, number];
}

const zero = (): Record<Facade, number> => ({ N: 0, E: 0, S: 0, W: 0 });

/** Same rules as the backend; returns every problem found instead of stopping at the first. */
export function analyse(p: Proposal): Analysis {
  const errors: string[] = [];
  if (!Number.isInteger(p.floors) || p.floors < 1 || p.floors > 10) errors.push("Floors must be a whole number from 1 to 10.");
  if (!(p.floor_height_m >= 2.4 && p.floor_height_m <= 5)) errors.push("Floor height must be 2.4–5 m.");
  const n = p.outline.length;
  if (n < 3) errors.push("Trace the building outline (at least 3 corners).");
  const simple = n >= 3 && isSimple(p.outline);
  if (n >= 3 && !simple) errors.push("The outline crosses itself.");
  const areaM2 = Math.abs(signedArea(p.outline));
  if (n >= 3 && (areaM2 < 10 || areaM2 > 5000)) errors.push(`Footprint is ${areaM2.toFixed(1)} m²; it must be 10–5000 m². Check the scale.`);
  const world = toWorld(p.outline, p.north_deg);
  const es = n >= 3 ? edges(world) : [];
  const facadeLength = zero(), glazed = zero();
  es.forEach((e) => (facadeLength[e.facade] += e.length_m));
  const spans = new Map<number, [number, number][]>();
  const check = (o: Opening, i: number, kind: string, withHeight: boolean) => {
    const e = es[o.edge];
    if (!e) return errors.push(`${kind} ${i + 1} is not on an outline edge.`);
    if (o.offset_m - o.width_m / 2 < 0.1 || o.offset_m + o.width_m / 2 > e.length_m - 0.1) errors.push(`${kind} ${i + 1} does not fit on its wall.`);
    if (withHeight) {
      const sill = o.sill_m ?? DEFAULT_SILL_M;
      if ((o.height_m ?? 0) + sill > p.floor_height_m - 0.05) errors.push(`${kind} ${i + 1} is taller than the floor.`);
      glazed[e.facade] += o.width_m * (o.height_m ?? 0);
    }
    const a = o.offset_m - o.width_m / 2, b = o.offset_m + o.width_m / 2;
    if ((spans.get(o.edge) ?? []).some(([s0, s1]) => a < s1 && s0 < b)) errors.push(`${kind} ${i + 1} overlaps another opening.`);
    spans.set(o.edge, [...(spans.get(o.edge) ?? []), [a, b]]);
  };
  p.windows.forEach((o, i) => check(o, i, "Window", true));
  p.doors.forEach((o, i) => check(o, i, "Door", false));
  const wwr = zero();
  for (const f of FACADES) {
    wwr[f] = facadeLength[f] ? glazed[f] / (facadeLength[f] * p.floor_height_m) : 0;
    if (wwr[f] > MAX_WWR) errors.push(`Windows cover ${(wwr[f] * 100).toFixed(0)}% of the ${f} facade; the engine allows ${MAX_WWR * 100}%.`);
  }
  const equivalentRect: [number, number] = [(facadeLength.N + facadeLength.S) / 2, (facadeLength.E + facadeLength.W) / 2];
  if (n >= 3 && simple && (equivalentRect[0] < 3 || equivalentRect[1] < 3)) errors.push("The outline needs walls facing all four directions.");
  return { ok: errors.length === 0, errors, world, edges: es, areaM2, facadeLength, wwr, equivalentRect };
}
