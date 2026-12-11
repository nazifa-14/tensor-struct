from typing import Literal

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


class Point2DSchema(BaseModel):
    x_m: float
    y_m: float


class OpeningGeometrySchema(BaseModel):
    id: str = Field(..., min_length=1)
    wall_edge_index: int = Field(..., ge=0)
    width_m: float = Field(..., gt=0.0)
    height_m: float = Field(..., gt=0.0)
    sill_height_m: float = Field(default=0.9, ge=0.0)
    overhang_depth_m: float = Field(default=0.0, ge=0.0)
    u_value_w_m2k: float = Field(default=5.6, gt=0.0)


class ZoneGeometrySchema(BaseModel):
    zone_id: str = Field(..., min_length=1)
    name: str = Field(..., min_length=1)
    archetype: Archetype
    vertices: list[Point2DSchema] = Field(..., min_length=4)
    floor_level: int = Field(default=0, ge=0)
    ceiling_height_m: float = Field(default=3.0, gt=0.0)
    openings: list[OpeningGeometrySchema] = Field(default_factory=list)


class GeometryProposalSchema(BaseModel):
    proposal_id: str = Field(..., min_length=1)
    name: str = Field(..., min_length=1)
    archetype: Archetype
    zones: list[ZoneGeometrySchema] = Field(..., min_length=1)
    is_confirmed: bool = False
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    assumptions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class ClassifiedSurfaceSchema(BaseModel):
    zone_id: str
    surface_type: Literal["wall", "roof", "opening"]
    surface_id: str
    area_m2: float = Field(..., ge=0.0)
    azimuth_deg: float = Field(..., ge=0.0, lt=360.0)
    tilt_deg: float = Field(..., ge=0.0, le=180.0)
    exposure_class: Literal["exposed_exterior", "shaded_exterior", "adiabatic_interior"]
    shaded_frac: float = Field(..., ge=0.0, le=1.0)


class BuildingGeometrySummarySchema(BaseModel):
    building_id: str
    is_confirmed: Literal[True] = True
    total_floor_area_m2: float = Field(..., gt=0.0)
    total_volume_m3: float = Field(..., gt=0.0)
    total_gross_wall_area_m2: float = Field(..., gt=0.0)
    total_opening_area_m2: float = Field(..., ge=0.0)
    overall_wwr_frac: float = Field(..., ge=0.0, le=1.0)
    overall_wwr_pct: float = Field(..., ge=0.0, le=100.0)
    neighbors: dict[str, list[str]] = Field(default_factory=dict)
    classified_surfaces: list[ClassifiedSurfaceSchema] = Field(default_factory=list)
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    assumptions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
