from typing import Literal

from pydantic import BaseModel, Field

from .common import UncertaintyMetadata


class ClimateProfileSchema(BaseModel):
    station_name: str = Field(..., min_length=1, max_length=120)
    region: str = Field(..., min_length=1, max_length=80)
    latitude_deg: float = Field(..., ge=-90.0, le=90.0)
    longitude_deg: float = Field(..., ge=-180.0, le=180.0)
    design_dry_bulb_degc: float = Field(..., ge=-60.0, le=60.0)
    design_wet_bulb_degc: float = Field(..., ge=-60.0, le=50.0)
    annual_cooling_degree_days_k_delta: float = Field(..., ge=0.0)
    peak_solar_irradiance_w_m2: float = Field(..., ge=0.0, le=1500.0)
    prevailing_wind_deg: float = Field(default=180.0, ge=0.0, lt=360.0)
    relative_humidity_pct: float = Field(..., ge=0.0, le=100.0)
    uncertainty: UncertaintyMetadata


class WeatherProvenanceSchema(BaseModel):
    source: str
    period: str
    weather_sha256: str = Field(..., min_length=64, max_length=64)
    retrieved_at: str | None = None
    license: str | None = None
    station_name: str | None = None
    missingness_frac: float = Field(..., ge=0.0, le=1.0)
    missing_counts: dict[str, int] = Field(default_factory=dict)


class SolarExposureSchema(BaseModel):
    surface_name: str
    timestamp_iso: str
    solar_zenith_deg: float = Field(..., ge=0.0, le=180.0)
    solar_azimuth_deg: float = Field(..., ge=0.0, le=360.0)
    poa_global_w_m2: float = Field(..., ge=0.0)
    shaded_frac: float = Field(..., ge=0.0, le=1.0)
    net_irradiance_w_m2: float = Field(..., ge=0.0)
    uncertainty: UncertaintyMetadata


class ScenarioMorphSummarySchema(BaseModel):
    scenario_name: str
    scenario_tag: Literal["scenario_not_forecast"] = "scenario_not_forecast"
    is_scenario: Literal[True] = True
    delta_dry_bulb_k_delta: float
    delta_rh_pct: float = 0.0
    record_count: int = Field(..., ge=0)
    base_provenance: WeatherProvenanceSchema
    note: str
    uncertainty: UncertaintyMetadata


class VentilationContextSchema(BaseModel):
    outdoor_dry_bulb_degc: float | None = Field(default=None, ge=-60.0, le=60.0)
    indoor_dry_bulb_degc: float | None = Field(default=None, ge=-60.0, le=60.0)
    relative_humidity_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    aqi_us: float | None = Field(default=None, ge=0.0)
    ambient_noise_dba: float | None = Field(default=None, ge=0.0)
    wind_speed_m_s: float | None = Field(default=None, ge=0.0)


class VentilationAssessmentSchema(BaseModel):
    suitable_for_natural_ventilation: bool
    flags: list[str] = Field(default_factory=list)
    cooling_potential_k_delta: float | None = None
    missing_inputs: list[str] = Field(default_factory=list)
    uncertainty: UncertaintyMetadata
