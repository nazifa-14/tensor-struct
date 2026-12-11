from enum import Enum
from pydantic import BaseModel, Field


class Archetype(str, Enum):
    APARTMENT = "apartment"
    CLASSROOM = "classroom"
    OFFICE = "office"
    COMMERCIAL = "commercial"


class UncertaintyMetadata(BaseModel):
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    uncertainty_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    assumptions: list[str] = Field(default_factory=list)
    data_source: str | None = None
