import { test } from "node:test";
import assert from "node:assert/strict";
import { buildingToMeshSpec, facadeLength, FACADES, windowArea, type BuildingGeom } from "./meshSpec.ts";

const house: BuildingGeom = { width_m: 8, depth_m: 10, floors: 2, floor_height_m: 3, wwr: { N: 0.2, E: 0.15, S: 0.8, W: 0 } };

test("window-to-wall ratio of the mesh matches the engine input on every facade", () => {
  const boxes = buildingToMeshSpec(house);
  for (const f of FACADES) {
    const gross = facadeLength(house, f) * house.floors * house.floor_height_m;
    assert.ok(Math.abs(windowArea(boxes, f) / gross - house.wwr[f]) < 1e-9, f);
  }
});

test("massing volume, slabs and shading fins", () => {
  const plain = buildingToMeshSpec(house);
  const mass = plain.find((b) => b.kind === "mass")!;
  assert.deepEqual(mass.size, [8, 6, 10]);
  assert.equal(plain.filter((b) => b.kind === "slab").length, 1);
  assert.equal(plain.filter((b) => b.kind === "fin").length, 0);
  const shaded = buildingToMeshSpec(house, { shading: true });
  assert.equal(shaded.filter((b) => b.kind === "fin").length, plain.filter((b) => b.kind === "window").length);
});

test("windows sit outside the facade they belong to", () => {
  for (const b of buildingToMeshSpec(house).filter((b) => b.kind === "window")) {
    if (b.facade === "S") assert.ok(b.position[2] > house.depth_m / 2);
    if (b.facade === "N") assert.ok(b.position[2] < -house.depth_m / 2);
    if (b.facade === "E") assert.ok(b.position[0] > house.width_m / 2);
  }
});
