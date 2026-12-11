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
