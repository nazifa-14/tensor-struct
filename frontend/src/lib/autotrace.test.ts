import { test } from "node:test";
import assert from "node:assert/strict";
import { suggestOutline } from "./autotrace.ts";
import { rectanglePlan } from "./trace.ts";
import { analyse } from "./geometry.ts";

function canvas(W: number, H: number, draw: (x: number, y: number) => boolean) {
  const data = new Uint8ClampedArray(W * H * 4);
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    const v = draw(x, y) ? 20 : 250;
    data.set([v, v, v, 255], (y * W + x) * 4);
  }
  return { width: W, height: H, data };
}

test("suggests the outer wall rectangle with high confidence", () => {
  const wall = (x: number, y: number) =>
    (x >= 40 && x <= 340 && (Math.abs(y - 40) <= 2 || Math.abs(y - 240) <= 2)) ||
    (y >= 40 && y <= 240 && (Math.abs(x - 40) <= 2 || Math.abs(x - 340) <= 2)) ||
    (x === 190 && y > 40 && y < 140); // a short internal wall must not move the outline
  const s = suggestOutline(canvas(400, 300, wall))!;
  const [[l, t], [r], [, b]] = s.outline;
  assert.deepEqual([l, t, r, b], [40, 40, 340, 240], JSON.stringify(s.outline));
  assert.ok(s.confidence > 0.9);
});

test("returns null for a blank image", () => {
  assert.equal(suggestOutline(canvas(200, 200, () => false)), null);
});

test("rectangle plan from dimensions reaches the requested WWR", () => {
  const plan = rectanglePlan(12, 9, 3, { N: 0.2, E: 0.1, S: 0.3, W: 0 });
  const a = analyse({ schema_version: "geometry-proposal/1", units: "m", north_deg: 0, floors: 3, floor_height_m: 3,
    outline: plan.outline, rooms: [], windows: plan.windows, doors: [] });
  assert.ok(a.ok, a.errors.join("; "));
  for (const [f, v] of [["N", 0.2], ["E", 0.1], ["S", 0.3], ["W", 0]] as const) assert.ok(Math.abs(a.wwr[f] - v) < 0.01, `${f} ${a.wwr[f]}`);
});
