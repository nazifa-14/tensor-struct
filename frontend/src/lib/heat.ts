import { HEAT_STOPS } from "./tokens";

/** Sequential heat colour for t inside [lo, hi]; data overlays only. */
export function heatColor(t: number, [lo, hi]: [number, number]) {
  const f = Math.max(0, Math.min(1, (t - lo) / (hi - lo || 1))) * (HEAT_STOPS.length - 1);
  const i = Math.min(HEAT_STOPS.length - 2, Math.floor(f));
  const k = f - i;
  return "#" + [1, 3, 5]
    .map((o) => Math.round(parseInt(HEAT_STOPS[i].slice(o, o + 2), 16) * (1 - k) + parseInt(HEAT_STOPS[i + 1].slice(o, o + 2), 16) * k)
      .toString(16).padStart(2, "0"))
    .join("");
}
