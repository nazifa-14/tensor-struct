// Assisted plan reading: proposes the outer rectangle of a drawn plan from dark-pixel projections.
// It is a suggestion with a confidence score; the user must check it and confirm the geometry.
import type { Px } from "./trace.ts";

export interface Pixels { width: number; height: number; data: Uint8ClampedArray | number[] }

export function suggestOutline(img: Pixels, threshold = 110): { outline: Px[]; confidence: number } | null {
  const { width: W, height: H, data } = img;
  const dark = (x: number, y: number) => {
    const i = (y * W + x) * 4;
    return (0.299 * data[i] + 0.587 * data[i + 1] + 0.114 * data[i + 2]) < threshold && data[i + 3] > 128;
  };
  const rows = new Array(H).fill(0), cols = new Array(W).fill(0);
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (dark(x, y)) { rows[y]++; cols[x]++; }
  const rowMax = Math.max(...rows), colMax = Math.max(...cols);
  if (rowMax < W * 0.1 || colMax < H * 0.1) return null; // no long wall lines
  // walls are the long straight runs: the outermost bands of rows and columns with a large share of dark
  // pixels; take each band's centre so a thick drawn wall line maps to its centreline
  const band = (counts: number[], max: number, fromEnd: boolean) => {
    const n = counts.length, at = (k: number) => counts[fromEnd ? n - 1 - k : k];
    let a = 0;
    while (a < n && at(a) < max * 0.5) a++;
    let b = a;
    while (b + 1 < n && at(b + 1) >= max * 0.5) b++;
    const [lo, hi] = fromEnd ? [n - 1 - b, n - 1 - a] : [a, b];
    return (lo + hi) / 2; // exact centre; rounding here would shift opposite walls in opposite directions
  };
  const top = band(rows, rowMax, false), bottom = band(rows, rowMax, true);
  const left = band(cols, colMax, false), right = band(cols, colMax, true);
  if (right - left < W * 0.1 || bottom - top < H * 0.1) return null;
  // confidence: share of the suggested perimeter that lies on dark pixels (within 2 px)
  let hit = 0, total = 0;
  const near = (x: number, y: number) => {
    for (let dy = -2; dy <= 2; dy++) for (let dx = -2; dx <= 2; dx++) {
      const X = x + dx, Y = y + dy;
      if (X >= 0 && Y >= 0 && X < W && Y < H && dark(X, Y)) return true;
    }
    return false;
  };
  for (let x = left; x <= right; x += 2) { total += 2; hit += Number(near(x, top)) + Number(near(x, bottom)); }
  for (let y = top; y <= bottom; y += 2) { total += 2; hit += Number(near(left, y)) + Number(near(right, y)); }
  return { outline: [[left, top], [right, top], [right, bottom], [left, bottom]], confidence: Math.round((hit / total) * 100) / 100 };
}
