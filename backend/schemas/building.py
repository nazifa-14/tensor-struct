from pydantic import BaseModel, Field

from .common import Archetype, UncertaintyMetadata


class ZoneSchema(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    archetype: Archetype
    floor_area_m2: float = Field(..., gt=0.0)
    ceiling_height_m: float = Field(default=3.0, gt=0.0)
    window_to_wall_ratio_pct: float = Field(default=25.0, ge=0.0, le=100.0)
    orientation_deg: float = Field(default=0.0, ge=0.0, lt=360.0)
    occupancy_density_m2_per_person: float | None = Field(default=None, gt=0.0)
    uncertainty: UncertaintyMetadata


class BuildingSchema(BaseModel):
    name: str = Field(..., min_length=1, max_length=160)
    archetype: Archetype
    latitude_deg: float = Field(..., ge=-90.0, le=90.0)
    longitude_deg: float = Field(..., ge=-180.0, le=180.0)
    gross_floor_area_m2: float = Field(..., gt=0.0)
    roof_area_m2: float = Field(..., gt=0.0)
    wall_area_m2: float = Field(..., gt=0.0)
    floors: int = Field(default=1, ge=1)
    orientation_deg: float = Field(default=0.0, ge=0.0, lt=360.0)
    window_to_wall_ratio_pct: float = Field(default=25.0, ge=0.0, le=100.0)
    u_value_wall_w_m2k: float = Field(..., gt=0.0)
    u_value_roof_w_m2k: float = Field(..., gt=0.0)
    u_value_window_w_m2k: float = Field(..., gt=0.0)
    zones: list[ZoneSchema] = Field(default_factory=list)
    uncertainty: UncertaintyMetadata
