from pydantic import BaseModel, Field

from .common import UncertaintyMetadata


class RCZoneInputSchema(BaseModel):
    zone_id: str = Field(..., min_length=1)
    floor_area_m2: float = Field(..., gt=0.0)
    volume_m3: float = Field(..., gt=0.0)
    opaque_ua_w_k: float = Field(..., gt=0.0)
    glazing_ua_w_k: float = Field(..., ge=0.0)
    solar_gain_factor_m2: float = Field(..., ge=0.0)
    thermal_capacitance_j_k: float = Field(..., gt=0.0)
    internal_gains_w: float = Field(default=0.0, ge=0.0)
    infiltration_ach: float = Field(default=0.5, ge=0.0)
    is_conditioned: bool = False
    cooling_setpoint_degc: float | None = Field(default=None, ge=15.0, le=35.0)
    max_cooling_capacity_w: float = Field(default=0.0, ge=0.0)


class ThermalSimulationSummarySchema(BaseModel):
    zone_id: str
    is_conditioned: bool
    peak_indoor_degc: float
    mean_indoor_degc: float
    total_cooling_kwh: float | None = None
    adaptive_exceedance_hours: int | None = None
    adaptive_exceedance_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    setpoint_unmet_hours: int | None = None
    setpoint_unmet_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    uncertainty: UncertaintyMetadata
    limitations: list[str] = Field(default_factory=list)
