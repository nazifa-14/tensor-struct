// JS-side design tokens: 3D materials and data-overlay colours. UI colours live in globals.css.

/** Base model palette: no saturated colours on the building itself. */
export const MATERIALS = {
  concrete: "#ece8df",
  concreteDark: "#d4cec2",
  roof: "#a8a196",
  coolRoof: "#fbfaf6",
  insulation: "#e8d9a8",
  frame: "#2a2e33",
  glass: "#bcd0dc",
  glassLowE: "#7f9fae",
  fin: "#e2ddd3",
  vent: "#4a4f55",
  ground: "#f7f3eb",
  edge: "#2a2e33",
  xray: "#3a5a7a",
  tree: "#a7b39a",
  trunk: "#8a7b68",
  person: "#6b675f",
} as const;

/** Sequential heat scale, reserved for data overlays only. */
export const HEAT_STOPS = ["#5b7c99", "#a9c2c9", "#efe3c4", "#e0a061", "#b4532a"];

export const HEAT_GRADIENT = `linear-gradient(to right, ${HEAT_STOPS.join(", ")})`;

export const SPACE = [0, 4, 8, 16, 24, 32, 48, 64, 96] as const;
