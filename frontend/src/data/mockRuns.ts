export interface MockParetoOption {
  id: string;
  label: string;
  interventions: string[];
  costTier: "Low" | "Moderate" | "High";
  coolingTier: "Baseline" | "Moderate" | "Strong";
  isIllustrative: true;
  scenarioTag: "scenario_not_forecast";
}

export const ILLUSTRATIVE_PARETO_OPTIONS: MockParetoOption[] = [
  {
    id: "mock-baseline",
    label: "Baseline RCC Envelope (Unmodified)",
    interventions: [],
    costTier: "Low",
    coolingTier: "Baseline",
    isIllustrative: true,
    scenarioTag: "scenario_not_forecast",
  },
  {
    id: "mock-cool-roof",
    label: "Elastomeric Cool Roof Coating",
    interventions: ["cool-roof-elastomeric-coat"],
    costTier: "Low",
    coolingTier: "Moderate",
    isIllustrative: true,
    scenarioTag: "scenario_not_forecast",
  },
  {
    id: "mock-bundle",
    label: "Cool Roof + Exterior Bamboo Louvers",
    interventions: ["cool-roof-elastomeric-coat", "exterior-bamboo-louver-shading"],
    costTier: "Moderate",
    coolingTier: "Strong",
    isIllustrative: true,
    scenarioTag: "scenario_not_forecast",
  },
];
