const STOPS = ["#8fa3b0", "#e3c9a0", "#b4532a"];

export const TEMP_GRADIENT = `linear-gradient(to right, ${STOPS.join(", ")})`;

/** Sequential colour for a temperature inside [lo, hi]. */
export function tempColor(t: number, [lo, hi]: [number, number]) {
  const f = Math.max(0, Math.min(1, (t - lo) / (hi - lo || 1))) * (STOPS.length - 1);
  const i = Math.min(STOPS.length - 2, Math.floor(f));
  const k = f - i;
  return "#" + [1, 3, 5]
    .map((o) => Math.round(parseInt(STOPS[i].slice(o, o + 2), 16) * (1 - k) + parseInt(STOPS[i + 1].slice(o, o + 2), 16) * k)
      .toString(16).padStart(2, "0"))
    .join("");
}
