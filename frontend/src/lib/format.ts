export const num = (n: number, digits = 0) =>
  n.toLocaleString("en-US", { maximumFractionDigits: digits, minimumFractionDigits: digits });

/** Cost range; with a likely value it reads min / likely / max. */
export const bdt = (low: number, high: number, likely?: number) =>
  low === 0 && high === 0 ? "No cost" : likely === undefined ? `BDT ${num(low)} – ${num(high)}` : `BDT ${num(low)} / ${num(likely)} / ${num(high)}`;

export const modeLabel = (m: string) => (m === "conditioned" ? "Air-conditioned" : "Free-running");

/** Synthetic-calendar label for an hour index; the climate is synthetic, the calendar is only for orientation. */
export function hourLabel(startDoy: number, index: number) {
  const date = new Date(Date.UTC(2025, 0, startDoy + Math.floor(index / 24)));
  const day = date.toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });
  return `${day}, ${String(index % 24).padStart(2, "0")}:00`;
}

export const FLAG_TEXT: Record<string, string> = {
  SYNTHETIC_CLIMATE_NOT_MEASURED:
    "Weather is synthetic, not measured. Compare packages with each other; do not read results as real conditions.",
  COSTS_ARE_PLACEHOLDERS: "Cost ranges are unsourced placeholders, not contractor quotes.",
  G1_NOT_INDEPENDENTLY_VALIDATED: "The thermal model has not yet been checked against EnergyPlus (gate G1).",
  SENSIBLE_ONLY_COOLING_NO_LATENT: "Cooling covers sensible heat only. Dehumidification load is not included.",
  TRACED_PLAN_MODELLED_AS_EQUIVALENT_RECTANGLE:
    "Your traced outline is simulated as a rectangle with the same facade lengths per orientation; the 3D view shows the traced shape.",
  ASHRAE55_PREVAILING_MEAN_OUTSIDE_10_33_5C_CLAMPED:
    "Outdoor prevailing mean left the range ASHRAE 55 covers; the comfort limit was clamped to the range edge.",
};
