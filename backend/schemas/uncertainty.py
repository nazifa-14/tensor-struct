from typing import Literal

from pydantic import BaseModel, Field

from .common import UncertaintyMetadata


class QuantileSummarySchema(BaseModel):
    p10: float
    p50: float
    p90: float
    min_val: float
    max_val: float
    spread_p90_p10: float = Field(..., ge=0.0)


class MonteCarloResultSchema(BaseModel):
    design_id: str
    n_samples: int = Field(..., ge=2)
    seed: int
    peak_indoor_degc: QuantileSummarySchema
    exceedance_hours: QuantileSummarySchema | None = None
    cooling_kwh: QuantileSummarySchema | None = None
    cost_bdt: QuantileSummarySchema
    scenario_tag: Literal["scenario_not_forecast"] = "scenario_not_forecast"
    is_scenario: Literal[True] = True
    distribution_assumptions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    uncertainty: UncertaintyMetadata


class SensitivityRankSchema(BaseModel):
    parameter_name: str
    mu_abs_k_delta: float = Field(..., ge=0.0)
    sigma_k_delta: float = Field(..., ge=0.0)
    rank: int = Field(..., ge=1)
    bounds_note: str


class MorrisSensitivityResultSchema(BaseModel):
    design_id: str
    n_trajectories: int = Field(..., ge=2)
    seed: int
    target_metric: str
    rankings: list[SensitivityRankSchema] = Field(default_factory=list)
    scenario_tag: Literal["scenario_not_forecast"] = "scenario_not_forecast"
    is_scenario: Literal[True] = True
    uncertainty: UncertaintyMetadata
    limitations: list[str] = Field(default_factory=list)
