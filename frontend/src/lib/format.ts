export const num = (n: number, digits = 0) =>
  n.toLocaleString("en-US", { maximumFractionDigits: digits, minimumFractionDigits: digits });

export const bdt = (low: number, high: number) =>
  low === 0 && high === 0 ? "No cost" : `BDT ${num(low)} – ${num(high)}`;

export const shortHash = (h: string) => `${h.slice(0, 12)}…`;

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
  ASHRAE55_PREVAILING_MEAN_OUTSIDE_10_33_5C_CLAMPED:
    "Outdoor prevailing mean left the range ASHRAE 55 covers; the comfort limit was clamped to the range edge.",
};

export const STATUS_TEXT: Record<string, string> = {
  passed: "Passed",
  partial: "Partial",
  pending: "Pending",
  failed: "Failed",
};
