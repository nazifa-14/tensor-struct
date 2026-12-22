import { test } from "node:test";
import assert from "node:assert/strict";
import {
  bayWindows, buildingToMeshSpec, glazedAreaPerFloor, offsetPolygon, wallFaceAreaPerFloor,
  type Facade, type GeometryInput,
} from "./meshSpec.ts";

const FACADES: Facade[] = ["N", "E", "S", "W"];
const rect = (w: number, d: number): GeometryInput["footprint"] => [[-w / 2, -d / 2], [w / 2, -d / 2], [w / 2, d / 2], [-w / 2, d / 2]];
const house: GeometryInput = {
  footprint: rect(8, 10),
  floors: 2,
  floor_height_m: 3,
  facades: FACADES.map((facade, edge) => ({ edge, facade })),
  windows: null,
  wwr: { N: 0.2, E: 0.15, S: 0.8, W: 0 },
};
const len = (f: Facade) => (f === "N" || f === "S" ? 8 : 10);

test("window area in the generated model matches the engine WWR on every facade", () => {
  const spec = buildingToMeshSpec(house);
  for (const f of FACADES) {
    const gross = len(f) * house.floor_height_m;
    assert.ok(Math.abs(glazedAreaPerFloor(spec, f) / gross - house.wwr[f]) < 1e-9, f);
  }
});

test("bay rule: height from WWR capped at 0.85 floor height, ~2.4 m bays", () => {
  const low = bayWindows(12, 3, 0.2);
  assert.equal(low.length, 5);
  assert.ok(Math.abs(low[0].height - 0.75) < 1e-9 && Math.abs(low[0].width / (12 / 5) - 0.8) < 1e-9);
  const high = bayWindows(12, 3, 0.8);
  assert.ok(Math.abs(high[0].height - 0.85 * 3) < 1e-9 && high[0].width < 12 / 5);
});

test("walls plus glazing cover each facade exactly (openings are real holes)", () => {
  const spec = buildingToMeshSpec(house);
  for (const f of FACADES) {
    const gross = len(f) * house.floor_height_m;
    assert.ok(Math.abs(wallFaceAreaPerFloor(spec, f, 3) + glazedAreaPerFloor(spec, f) - gross) < 1e-6, f);
  }
});

test("traced windows are used as drawn", () => {
  const spec = buildingToMeshSpec({ ...house, windows: [{ edge: 2, offset_m: 3, width_m: 2, height_m: 1.5 }] });
  assert.equal(spec.windows.length, house.floors);
  assert.equal(glazedAreaPerFloor(spec, "S"), 3);
  assert.equal(glazedAreaPerFloor(spec, "N"), 0);
});

test("architectural parts: slabs, roof, parapet, core, zones, optional fins", () => {
  const spec = buildingToMeshSpec(house);
  assert.equal(spec.prisms.filter((p) => p.kind === "slab").length, 1);
  assert.equal(spec.prisms.filter((p) => p.kind === "roof").length, 1);
  assert.equal(spec.prisms.filter((p) => p.kind === "zone").length, 2);
  assert.equal(spec.boxes.filter((b) => b.kind === "parapet").length, 4);
  assert.ok(spec.prisms.some((p) => p.kind === "core"));
  assert.equal(spec.boxes.filter((b) => b.kind === "fin").length, 0);
  const shaded = buildingToMeshSpec(house, { shading: true, roofInsulation: true });
  assert.equal(shaded.boxes.filter((b) => b.kind === "fin").length, 3 * shaded.windows.length);
  assert.ok(shaded.prisms.some((p) => p.kind === "roofLayer"));
});

test("offset polygon grows a rectangle evenly", () => {
  const out = offsetPolygon(rect(8, 10), 0.25);
  assert.deepEqual(out.map(([x, z]) => [Math.round(x * 100) / 100, Math.round(z * 100) / 100]), [[-4.25, -5.25], [4.25, -5.25], [4.25, 5.25], [-4.25, 5.25]]);
});
