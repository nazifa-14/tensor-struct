from typing import Literal

from pydantic import BaseModel, Field

from .common import Archetype, CostRangeBDT, UncertaintyMetadata


class InterventionSchema(BaseModel):
    code: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=160)
    category: str = Field(..., min_length=1, max_length=64)
    material_id: str | None = None
    cost_per_m2: CostRangeBDT
    fixed_cost: CostRangeBDT | None = None
    target_u_value_w_m2k: float | None = Field(default=None, gt=0.0)
    solar_reflectance_frac: float | None = Field(default=None, ge=0.0, le=1.0)
    estimated_cooling_reduction_pct: float = Field(..., ge=0.0, le=100.0)
    applicable_archetypes: list[Archetype] = Field(..., min_length=1)
    uncertainty: UncertaintyMetadata


class InterventionApplicabilitySchema(BaseModel):
    intervention_id: str
    is_applicable: bool
    applicable_area_m2: float = Field(..., ge=0.0)
    infeasible_reasons: list[str] = Field(default_factory=list)
    missing_data_flags: list[str] = Field(default_factory=list)
    unsupported_assumptions: list[str] = Field(default_factory=list)


class ScenarioEvaluationSchema(BaseModel):
    scenario_id: str
    scenario_name: str
    scenario_tag: Literal["scenario_not_forecast"] = "scenario_not_forecast"
    is_scenario: Literal[True] = True
    delta_dry_bulb_k_delta: float
    applied_intervention_ids: list[str] = Field(default_factory=list)
    total_cost: CostRangeBDT
    baseline_peak_indoor_degc: float
    scenario_peak_indoor_degc: float
    peak_temp_change_k_delta: float
    baseline_cooling_kwh: float | None = None
    scenario_cooling_kwh: float | None = None
    cooling_reduction_pct: float | None = None
    baseline_exceedance_hours: int | None = None
    scenario_exceedance_hours: int | None = None
    overheat_hours_reduced: int | None = None
    assessments: list[InterventionApplicabilitySchema] = Field(default_factory=list)
    uncertainty: UncertaintyMetadata
    limitations: list[str] = Field(default_factory=list)
