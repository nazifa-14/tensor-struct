import { test } from "node:test";
import assert from "node:assert/strict";
import { analyse, type Proposal } from "./geometry.ts";

// Same fixture and expectations as tests/test_geometry.py, so both implementations agree.
const L_PLAN: Proposal = {
  schema_version: "geometry-proposal/1",
  units: "m",
  north_deg: 0,
  floors: 3,
  floor_height_m: 3,
  outline: [[0, 0], [12, 0], [12, 6], [6, 6], [6, 10], [0, 10]],
  rooms: [],
  windows: [
    { edge: 0, offset_m: 3, width_m: 2, height_m: 1.5 },
    { edge: 0, offset_m: 9, width_m: 2, height_m: 1.5 },
    { edge: 4, offset_m: 3, width_m: 2.4, height_m: 1.5 },
    { edge: 1, offset_m: 3, width_m: 1.2, height_m: 1.2 },
  ],
  doors: [],
};

test("facades, lengths and WWR match the Python engine", () => {
  const a = analyse(L_PLAN);
  assert.ok(a.ok, a.errors.join("; "));
  assert.deepEqual(a.edges.map((e) => e.facade), ["N", "E", "S", "E", "S", "W"]);
  assert.deepEqual(a.facadeLength, { N: 12, E: 10, S: 12, W: 10 });
  assert.equal(a.areaM2, 96);
  assert.ok(Math.abs(a.wwr.N - 6 / 36) < 1e-9 && Math.abs(a.wwr.S - 3.6 / 36) < 1e-9);
  assert.deepEqual(a.equivalentRect, [12, 10]);
});

test("north rotation", () => {
  const a = analyse({ ...L_PLAN, north_deg: 90 });
  assert.deepEqual(a.edges.slice(0, 2).map((e) => e.facade), ["W", "N"]);
});

test("reports problems instead of throwing", () => {
  const bad = analyse({ ...L_PLAN, outline: [[0, 0], [10, 10], [10, 0], [0, 10]], windows: [] });
  assert.ok(!bad.ok && bad.errors.some((e) => e.includes("crosses")));
  const overlap = analyse({ ...L_PLAN, windows: [...L_PLAN.windows, { edge: 0, offset_m: 3.5, width_m: 1, height_m: 1 }] });
  assert.ok(overlap.errors.some((e) => e.includes("overlaps")));
});
