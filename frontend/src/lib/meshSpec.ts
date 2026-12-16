// Pure geometry for the 3D massing (no React, no three.js) so it can be unit tested.
// Axes: x = east, y = up, z = south. Window areas match the engine: wwr x facade area per floor.

export type Facade = "N" | "E" | "S" | "W";
export const FACADES: Facade[] = ["N", "E", "S", "W"];

export interface BuildingGeom {
  width_m: number;
  depth_m: number;
  floors: number;
  floor_height_m: number;
  wwr: Record<Facade, number>;
}

export interface Box {
  kind: "mass" | "slab" | "roof" | "window" | "fin";
  facade?: Facade;
  floor?: number;
  position: [number, number, number];
  size: [number, number, number];
}

const WINDOW_HEIGHT = 1.5;
const PANEL = 0.04;
const OFFSET = 0.03;
const FIN_DEPTH = 0.6;

export function windowSize(facadeLength: number, floorHeight: number, wwr: number): [number, number] {
  const area = wwr * facadeLength * floorHeight;
  let h = Math.min(WINDOW_HEIGHT, 0.7 * floorHeight);
  let w = area / h;
  if (w > 0.9 * facadeLength) {
    w = 0.9 * facadeLength;
    h = area / w;
  }
  return [w, h];
}

export function facadeLength(b: BuildingGeom, f: Facade) {
  return f === "N" || f === "S" ? b.width_m : b.depth_m;
}

export function buildingToMeshSpec(b: BuildingGeom, opts: { shading?: boolean } = {}): Box[] {
  const { width_m: W, depth_m: D, floors, floor_height_m: fh } = b;
  const H = floors * fh;
  const boxes: Box[] = [{ kind: "mass", position: [0, H / 2, 0], size: [W, H, D] }];
  for (let f = 1; f < floors; f++) {
    boxes.push({ kind: "slab", floor: f, position: [0, f * fh, 0], size: [W + 0.2, 0.12, D + 0.2] });
  }
  boxes.push({ kind: "roof", position: [0, H + 0.1, 0], size: [W + 0.3, 0.2, D + 0.3] });

  for (const facade of FACADES) {
    if (b.wwr[facade] <= 0) continue;
    const ns = facade === "N" || facade === "S";
    const sign = facade === "S" || facade === "E" ? 1 : -1;
    const half = (ns ? D : W) / 2;
    const [w, h] = windowSize(facadeLength(b, facade), fh, b.wwr[facade]);
    for (let f = 0; f < floors; f++) {
      const y = f * fh + fh / 2;
      const out = sign * (half + OFFSET);
      boxes.push({
        kind: "window",
        facade,
        floor: f,
        position: ns ? [0, y, out] : [out, y, 0],
        size: ns ? [w, h, PANEL] : [PANEL, h, w],
      });
      if (opts.shading) {
        const fin = sign * (half + FIN_DEPTH / 2);
        boxes.push({
          kind: "fin",
          facade,
          floor: f,
          position: ns ? [0, y + h / 2 + 0.1, fin] : [fin, y + h / 2 + 0.1, 0],
          size: ns ? [w + 0.4, 0.08, FIN_DEPTH] : [FIN_DEPTH, 0.08, w + 0.4],
        });
      }
    }
  }
  return boxes;
}

/** Glazed area on one facade, from the window boxes. */
export function windowArea(boxes: Box[], facade: Facade) {
  return boxes
    .filter((b) => b.kind === "window" && b.facade === facade)
    .reduce((sum, b) => sum + b.size[1] * Math.max(b.size[0], b.size[2]), 0);
}
