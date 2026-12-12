from pydantic import BaseModel, Field

from .common import UncertaintyMetadata


class ParameterPosteriorSchema(BaseModel):
    name: str
    prior_mean: float
    prior_std: float = Field(..., gt=0.0)
    posterior_mean: float
    posterior_p10: float
    posterior_p90: float
    units_note: str


class HeldOutEvaluationSchema(BaseModel):
    n_held_out_obs: int = Field(..., ge=1)
    rmse_degc: float = Field(..., ge=0.0)
    mae_degc: float = Field(..., ge=0.0)
    bias_k_delta: float
    cvrmse_pct: float = Field(..., ge=0.0)
    nmbe_pct: float
    coverage_80_frac: float = Field(..., ge=0.0, le=1.0)
    coverage_80_pct: float = Field(..., ge=0.0, le=100.0)
    baseline_rmse_degc: float = Field(..., ge=0.0)
    skill_improvement_pct: float
    quality_flags: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class CalibrationReportSchema(BaseModel):
    sensor_id: str
    n_observations_used: int = Field(..., ge=1)
    train_rmse_k_delta: float = Field(..., ge=0.0)
    data_sha256: str = Field(..., min_length=64, max_length=64)
    missingness_frac: float = Field(..., ge=0.0, le=1.0)
    gap_count: int = Field(..., ge=0)
    quality_flags: list[str] = Field(default_factory=list)
    posteriors: list[ParameterPosteriorSchema] = Field(default_factory=list)
    held_out: HeldOutEvaluationSchema
    uncertainty: UncertaintyMetadata
    limitations: list[str] = Field(default_factory=list)
