from typing import Literal

from pydantic import BaseModel, Field

from .common import UncertaintyMetadata


class SurrogatePredictionSchema(BaseModel):
    model_id: str
    n_training_samples: int = Field(..., ge=8)
    train_rmse_k_delta: float = Field(..., ge=0.0)
    predicted_peak_degc: float
    interval_p10_degc: float
    interval_p90_degc: float
    uncertainty_k_delta: float = Field(..., ge=0.0)
    is_out_of_domain: bool
    domain_violations: list[str] = Field(default_factory=list)


class VerifiedSurrogateResultSchema(BaseModel):
    surrogate_prediction: SurrogatePredictionSchema
    physics_rechecked: bool
    triggers: list[str] = Field(default_factory=list)
    physics_peak_degc: float | None = None
    surrogate_error_k_delta: float | None = None
    final_peak_degc: float
    used_fallback: bool
    scenario_tag: Literal["scenario_not_forecast"] = "scenario_not_forecast"
    is_scenario: Literal[True] = True
    uncertainty: UncertaintyMetadata
    limitations: list[str] = Field(default_factory=list)
