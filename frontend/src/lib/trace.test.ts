import { test } from "node:test";
import assert from "node:assert/strict";
import { fitOpening, fromProposal, nearestEdge, scaleFrom, snapPoint, toProposal, type Calibration } from "./trace.ts";
import type { Proposal } from "./geometry.ts";

const cal: Calibration = { pxPerM: 40, originPx: [80, 80], northDeg: 10, floors: 5, floorHeight: 3 };
const sample: Proposal = {
  schema_version: "geometry-proposal/1", units: "m", north_deg: 10, floors: 5, floor_height_m: 3,
  outline: [[0, 0], [14, 0], [14, 8], [11, 8], [11, 11], [0, 11]],
  rooms: [{ name: "Living", polygon: [[0, 0], [7, 0], [7, 6], [0, 6]] }],
  windows: [{ edge: 0, offset_m: 3.5, width_m: 2, height_m: 1.5 }],
  doors: [],
  source: { kind: "sample", scale_px_per_m: 40 },
};

test("pixels <-> metres round-trip reproduces the sample proposal exactly", () => {
  assert.deepEqual(toProposal(fromProposal(sample, cal), cal, sample.source), sample);
});

test("scale from two points", () => {
  assert.equal(scaleFrom([0, 0], [300, 400], 10), 50);
  assert.equal(scaleFrom([0, 0], [0, 0], 10), null);
});

test("nearest edge and opening fit", () => {
  const sq: [number, number][] = [[0, 0], [100, 0], [100, 100], [0, 100]];
  const e = nearestEdge(sq, [50, 6]);
  assert.equal(e.edge, 0);
  assert.equal(e.t, 0.5);
  assert.equal(e.dist, 6);
  assert.deepEqual(fitOpening(4, 0.2, 1.5), { offset_m: 0.85, width_m: 1.5 });
  assert.deepEqual(fitOpening(1, 0.5, 1.5), { offset_m: 0.5, width_m: 0.8 });
});

test("snapping to vertices and axes", () => {
  assert.deepEqual(snapPoint([102, 3], [0, 0], [[100, 0]], 5, true), [100, 0]);
  assert.deepEqual(snapPoint([200, 7], [0, 0], [], 5, true), [200, 0]);
  assert.deepEqual(snapPoint([200, 70], [0, 0], [], 5, true), [200, 70]);
});
