from typing import Literal

from pydantic import BaseModel, Field

from .common import CostRangeBDT, UncertaintyMetadata


class OptimizationRequestSchema(BaseModel):
    building_id: str = Field(..., min_length=1)
    budget_bdt: float = Field(..., gt=0.0)
    target_cooling_reduction_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    max_payback_years: float | None = Field(default=None, gt=0.0)
    allowed_intervention_codes: list[str] | None = None
    uncertainty: UncertaintyMetadata


class SelectedInterventionSchema(BaseModel):
    code: str
    applied_area_m2: float = Field(..., gt=0.0)
    cost_range_bdt: CostRangeBDT
    cooling_reduction_pct: float = Field(..., ge=0.0, le=100.0)


class OptimizationResultSchema(BaseModel):
    building_id: str
    budget_bdt: float = Field(..., gt=0.0)
    total_cost_range_bdt: CostRangeBDT
    remaining_likely_budget_bdt: float = Field(..., ge=0.0)
    projected_cooling_reduction_pct: float = Field(..., ge=0.0, le=100.0)
    projected_peak_temp_drop_k_delta: float = Field(..., ge=0.0)
    selected_interventions: list[SelectedInterventionSchema] = Field(default_factory=list)
    uncertainty: UncertaintyMetadata


class PortfolioOptionSchema(BaseModel):
    bundle_ids: list[str]
    cost_range_bdt: CostRangeBDT
    peak_indoor_degc: float
    exceedance_hours: int = Field(..., ge=0)
    cooling_kwh: float | None = None
    is_feasible: bool
    hard_violations: list[str] = Field(default_factory=list)
    soft_warnings: list[str] = Field(default_factory=list)


class MultiObjectiveOptimizationResultSchema(BaseModel):
    scenario_tag: Literal["scenario_not_forecast"] = "scenario_not_forecast"
    is_scenario: Literal[True] = True
    budget_bdt: float = Field(..., gt=0.0)
    pareto_frontier: list[PortfolioOptionSchema] = Field(default_factory=list)
    infeasible_count: int = Field(..., ge=0)
    uncertainty: UncertaintyMetadata


class RobustPortfolioSchema(BaseModel):
    bundle_ids: list[str]
    scenario_deltas_k_delta: list[float]
    worst_case_peak_degc: float
    p90_peak_degc: float
    worst_case_exceedance_hours: int = Field(..., ge=0)
    peak_spread_k_delta: float = Field(..., ge=0.0)
    max_regret_k_delta: float = Field(..., ge=0.0)
    cost_range_bdt: CostRangeBDT
    is_feasible_all_scenarios: bool
    hard_violations: list[str] = Field(default_factory=list)
    soft_warnings: list[str] = Field(default_factory=list)
    scenario_tag: Literal["scenario_not_forecast"] = "scenario_not_forecast"
    is_scenario: Literal[True] = True
