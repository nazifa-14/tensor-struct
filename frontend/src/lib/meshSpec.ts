// Pure procedural architecture (no React, no three.js), so it can be unit tested.
// World axes: x = east, y = up, z = south. Footprints are [x, z] pairs in metres.
//
// The main volume is the engine's envelope exactly; the extra volumes (stair core above the roof,
// plant box, plinth, parapet, projecting slabs) are schematic and do not change facade areas.

export type Pt = [number, number];
export type Facade = "N" | "E" | "S" | "W";
export type PartKind =
  | "wall" | "frame" | "glass" | "slab" | "roof" | "roofLayer" | "parapet"
  | "core" | "plant" | "plinth" | "fin" | "vent" | "zone";

export interface Box { kind: PartKind; center: [number, number, number]; size: [number, number, number]; rotY: number }
export interface Prism { kind: PartKind; polygon: Pt[]; y0: number; y1: number; floor?: number }
export interface WindowInstance { edge: number; facade: Facade; floor: number; width: number; height: number; sill: number; offset: number }
export interface EdgeInfo { edge: number; facade: Facade; length: number; p0: Pt; p1: Pt; normal: Pt }
export interface Opening { edge: number; offset_m: number; width_m: number; height_m?: number; sill_m?: number }

export interface GeometryInput {
  footprint: Pt[];
  floors: number;
  floor_height_m: number;
  facades: { edge: number; facade: Facade }[];
  /** Traced windows (repeated on every floor); null means derive glazing bays from `wwr`. */
  windows: Opening[] | null;
  wwr: Record<Facade, number>;
}

export interface MeshSpec {
  boxes: Box[];
  prisms: Prism[];
  windows: WindowInstance[];
  edges: EdgeInfo[];
  height: number;
  bounds: { minX: number; maxX: number; minZ: number; maxZ: number };
}

export const WALL_T = 0.25;
export const SLAB_T = 0.25;
export const SLAB_OVERHANG = 0.25;
export const BAY_M = 2.4;
const GLASS_RECESS = 0.14;
const FRAME_T = 0.06;
const DEFAULT_SILL = 0.9;

export function signedArea(pts: Pt[]) {
  let a = 0;
  for (let i = 0; i < pts.length; i++) {
    const [x0, z0] = pts[i];
    const [x1, z1] = pts[(i + 1) % pts.length];
    a += x0 * z1 - x1 * z0;
  }
  return a / 2;
}

export function edgeInfo(footprint: Pt[], facades: GeometryInput["facades"]): EdgeInfo[] {
  const sign = signedArea(footprint) > 0 ? 1 : -1;
  return footprint.map((p0, i) => {
    const p1 = footprint[(i + 1) % footprint.length];
    const dx = p1[0] - p0[0], dz = p1[1] - p0[1];
    const length = Math.hypot(dx, dz);
    const normal: Pt = sign > 0 ? [dz / length, -dx / length] : [-dz / length, dx / length];
    return { edge: i, facade: facades.find((f) => f.edge === i)?.facade ?? "N", length, p0, p1, normal };
  });
}

/** Offset a simple polygon outward (d > 0) or inward (d < 0) with mitred corners. */
export function offsetPolygon(pts: Pt[], d: number): Pt[] {
  const es = edgeInfo(pts, []);
  const n = pts.length;
  return pts.map((p, i) => {
    const a = es[(i - 1 + n) % n].normal, b = es[i].normal;
    const mx = a[0] + b[0], mz = a[1] + b[1];
    const dot = (mx * b[0] + mz * b[1]);
    if (Math.abs(dot) < 1e-6) return [p[0] + b[0] * d, p[1] + b[1] * d];
    const k = Math.min(3, 1 / dot); // clamp very sharp mitres
    return [p[0] + mx * d * k, p[1] + mz * d * k];
  });
}

export function pointInPolygon([x, z]: Pt, pts: Pt[]) {
  let inside = false;
  for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
    const [xi, zi] = pts[i], [xj, zj] = pts[j];
    if ((zi > z) !== (zj > z) && x < ((xj - xi) * (z - zi)) / (zj - zi) + xi) inside = !inside;
  }
  return inside;
}

export function polygonCentroid(pts: Pt[]): Pt {
  const a = signedArea(pts);
  let cx = 0, cz = 0;
  for (let i = 0; i < pts.length; i++) {
    const [x0, z0] = pts[i], [x1, z1] = pts[(i + 1) % pts.length];
    const f = x0 * z1 - x1 * z0;
    cx += (x0 + x1) * f;
    cz += (z0 + z1) * f;
  }
  return [cx / (6 * a), cz / (6 * a)];
}

/** Glazing bays for an engine rectangle edge: area per floor equals wwr x length x floor height exactly. */
export function bayWindows(length: number, fh: number, wwr: number): { offset: number; width: number; height: number; sill: number }[] {
  if (wwr <= 0) return [];
  const n = Math.max(1, Math.round(length / BAY_M));
  const bay = length / n;
  const height = Math.min(0.85 * fh, (wwr * fh) / 0.8);
  const width = bay * ((wwr * fh) / height);
  const sill = Math.max(0.1, (fh - height) / 2);
  return Array.from({ length: n }, (_, i) => ({ offset: bay * (i + 0.5), width, height, sill }));
}

function along(e: EdgeInfo, u: number, inward: number): Pt {
  const ux = (e.p1[0] - e.p0[0]) / e.length, uz = (e.p1[1] - e.p0[1]) / e.length;
  return [e.p0[0] + ux * u - e.normal[0] * inward, e.p0[1] + uz * u - e.normal[1] * inward];
}

function edgeBox(kind: PartKind, e: EdgeInfo, u0: number, u1: number, y0: number, y1: number, inward: number, depth: number): Box {
  const [x, z] = along(e, (u0 + u1) / 2, inward);
  const rotY = -Math.atan2(e.p1[1] - e.p0[1], e.p1[0] - e.p0[0]);
  return { kind, center: [x, (y0 + y1) / 2, z], size: [u1 - u0, y1 - y0, depth], rotY };
}

export function buildingToMeshSpec(g: GeometryInput, opts: { shading?: boolean; vents?: boolean; roofInsulation?: boolean } = {}): MeshSpec {
  const fh = g.floor_height_m, floors = g.floors, H = fh * floors;
  const edges = edgeInfo(g.footprint, g.facades);
  const boxes: Box[] = [], prisms: Prism[] = [], windows: WindowInstance[] = [];

  for (const e of edges) {
    const openings = g.windows
      ? g.windows.filter((w) => w.edge === e.edge).map((w) => ({ offset: w.offset_m, width: w.width_m, height: w.height_m ?? 1.5, sill: w.sill_m ?? DEFAULT_SILL }))
      : bayWindows(e.length, fh, g.wwr[e.facade]);
    openings.sort((a, b) => a.offset - b.offset);
    for (let f = 0; f < floors; f++) {
      const base = f * fh;
      let u = 0;
      for (const o of openings) {
        const a = o.offset - o.width / 2, b = o.offset + o.width / 2;
        if (a > u) boxes.push(edgeBox("wall", e, u, a, base, base + fh, WALL_T / 2, WALL_T));
        boxes.push(edgeBox("wall", e, a, b, base, base + o.sill, WALL_T / 2, WALL_T));
        boxes.push(edgeBox("wall", e, a, b, base + o.sill + o.height, base + fh, WALL_T / 2, WALL_T));
        // frame set into the reveal, glass recessed behind the outer face
        const y0 = base + o.sill, y1 = y0 + o.height;
        boxes.push(edgeBox("frame", e, a, b, y0, y0 + FRAME_T, GLASS_RECESS / 2, GLASS_RECESS));
        boxes.push(edgeBox("frame", e, a, b, y1 - FRAME_T, y1, GLASS_RECESS / 2, GLASS_RECESS));
        boxes.push(edgeBox("frame", e, a, a + FRAME_T, y0, y1, GLASS_RECESS / 2, GLASS_RECESS));
        boxes.push(edgeBox("frame", e, b - FRAME_T, b, y0, y1, GLASS_RECESS / 2, GLASS_RECESS));
        if (o.width > 1.6) boxes.push(edgeBox("frame", e, o.offset - FRAME_T / 2, o.offset + FRAME_T / 2, y0, y1, GLASS_RECESS, 0.04)); // mullion
        boxes.push(edgeBox("glass", e, a, b, y0, y1, GLASS_RECESS, 0.02));
        if (opts.shading) {
          boxes.push(edgeBox("fin", e, a - 0.15, b + 0.15, y1 + 0.08, y1 + 0.16, -0.3, 0.6));
          boxes.push(edgeBox("fin", e, a - 0.12, a - 0.04, y0, y1 + 0.08, -0.22, 0.45));
          boxes.push(edgeBox("fin", e, b + 0.04, b + 0.12, y0, y1 + 0.08, -0.22, 0.45));
        }
        if (opts.vents && o.sill > 0.45) boxes.push(edgeBox("vent", e, o.offset - o.width * 0.3, o.offset + o.width * 0.3, y0 - 0.3, y0 - 0.1, -0.02, 0.05));
        windows.push({ edge: e.edge, facade: e.facade, floor: f, width: o.width, height: o.height, sill: o.sill, offset: o.offset });
        u = b;
      }
      if (u < e.length) boxes.push(edgeBox("wall", e, u, e.length, base, base + fh, WALL_T / 2, WALL_T));
    }
  }

  const slab = offsetPolygon(g.footprint, SLAB_OVERHANG);
  for (let f = 1; f < floors; f++) prisms.push({ kind: "slab", polygon: slab, y0: f * fh - SLAB_T / 2, y1: f * fh + SLAB_T / 2 });
  prisms.push({ kind: "roof", polygon: slab, y0: H, y1: H + 0.3 });
  if (opts.roofInsulation) prisms.push({ kind: "roofLayer", polygon: offsetPolygon(g.footprint, 0.05), y0: H + 0.3, y1: H + 0.48 });
  prisms.push({ kind: "plinth", polygon: offsetPolygon(g.footprint, 0.35), y0: 0, y1: 0.3 });

  // parapet along the roof edge
  for (const e of edgeInfo(slab, [])) boxes.push(edgeBox("parapet", e, 0, e.length, H + 0.3, H + 1.2, 0.075, 0.15));

  // schematic stair core rising above the roof, plus a plant box, when the centroid is inside the plan
  const c = polygonCentroid(g.footprint);
  if (pointInPolygon(c, g.footprint)) {
    prisms.push({ kind: "core", polygon: [[c[0] - 1.3, c[1] - 1.3], [c[0] + 1.3, c[1] - 1.3], [c[0] + 1.3, c[1] + 1.3], [c[0] - 1.3, c[1] + 1.3]], y0: 0, y1: H + 2.9 });
    const p: Pt = [c[0] + 2.6, c[1]];
    if (pointInPolygon([p[0] + 0.9, p[1]], g.footprint)) {
      prisms.push({ kind: "plant", polygon: [[p[0], p[1] - 0.6], [p[0] + 1.6, p[1] - 0.6], [p[0] + 1.6, p[1] + 0.6], [p[0], p[1] + 0.6]], y0: H + 0.3, y1: H + 1.5 });
    }
  }

  // one zone volume per floor (single thermal zone, coloured by the stored series)
  const zone = offsetPolygon(g.footprint, -(WALL_T + 0.1));
  for (let f = 0; f < floors; f++) prisms.push({ kind: "zone", polygon: zone, y0: f * fh + 0.2, y1: (f + 1) * fh - 0.25, floor: f });

  const xs = g.footprint.map((p) => p[0]), zs = g.footprint.map((p) => p[1]);
  return { boxes, prisms, windows, edges, height: H, bounds: { minX: Math.min(...xs), maxX: Math.max(...xs), minZ: Math.min(...zs), maxZ: Math.max(...zs) } };
}

/** Glazed area per facade per floor from the window instances (for tests and callouts). */
export function glazedAreaPerFloor(spec: MeshSpec, facade: Facade) {
  return spec.windows.filter((w) => w.facade === facade && w.floor === 0).reduce((s, w) => s + w.width * w.height, 0);
}

/** Box wall face area (outer face) per facade per floor; with glazing it must equal the gross facade area. */
export function wallFaceAreaPerFloor(spec: MeshSpec, facade: Facade, fh: number) {
  return spec.boxes
    .filter((b) => b.kind === "wall" && b.center[1] < fh && spec.edges.some((e) => e.facade === facade && onEdge(e, b)))
    .reduce((s, b) => s + b.size[0] * b.size[1], 0);
}

function onEdge(e: EdgeInfo, b: Box) {
  if (Math.abs(-Math.atan2(e.p1[1] - e.p0[1], e.p1[0] - e.p0[0]) - b.rotY) > 1e-9) return false; // same orientation
  // centre lies WALL_T/2 inside the edge line
  const [x, z] = [b.center[0] + e.normal[0] * (WALL_T / 2), b.center[2] + e.normal[1] * (WALL_T / 2)];
  const cross = (e.p1[0] - e.p0[0]) * (z - e.p0[1]) - (e.p1[1] - e.p0[1]) * (x - e.p0[0]);
  return Math.abs(cross / e.length) < 1e-6;
}
