from pydantic import BaseModel, Field

from .common import Archetype, UncertaintyMetadata


class DetectedRoomSchema(BaseModel):
    room_id: str
    label: str
    width_m: float | None = Field(default=None, gt=0.0)
    height_m: float | None = Field(default=None, gt=0.0)
    area_m2: float | None = Field(default=None, gt=0.0)
    fill_ratio_frac: float = Field(..., ge=0.0, le=1.0)
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    ambiguity_flags: list[str] = Field(default_factory=list)


class DetectedOpeningSchema(BaseModel):
    opening_id: str
    room_id: str
    wall_edge_index: int = Field(..., ge=0)
    width_m: float | None = Field(default=None, gt=0.0)
    height_m: float | None = Field(default=None, gt=0.0)
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    ambiguity_flags: list[str] = Field(default_factory=list)


class FloorplanExtractionSchema(BaseModel):
    extraction_id: str
    px_per_m: float | None = Field(default=None, gt=0.0)
    scale_valid: bool
    rooms: list[DetectedRoomSchema] = Field(default_factory=list)
    openings: list[DetectedOpeningSchema] = Field(default_factory=list)
    overall_confidence_score: float = Field(..., ge=0.0, le=1.0)
    ambiguity_flags: list[str] = Field(default_factory=list)
    requires_human_review: bool = True
    uncertainty: UncertaintyMetadata
    limitations: list[str] = Field(default_factory=list)


class FloorplanHumanOverridesSchema(BaseModel):
    confirmed: bool = False
    px_per_m_override: float | None = Field(default=None, gt=0.0)
    ceiling_height_m_override: float | None = Field(default=None, gt=0.0)
    room_label_overrides: dict[str, str] = Field(default_factory=dict)
    exclude_room_ids: list[str] = Field(default_factory=list)
    archetype: Archetype = Archetype.APARTMENT
