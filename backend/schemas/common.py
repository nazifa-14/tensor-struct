from datetime import date
from enum import Enum
from pydantic import BaseModel, Field, model_validator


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


class CostRangeBDT(BaseModel):
    min_bdt: float = Field(..., ge=0.0)
    likely_bdt: float = Field(..., ge=0.0)
    max_bdt: float = Field(..., ge=0.0)
    source: str | None = None
    updated_date: date | None = None
    region: str | None = None
    price_basis: str | None = None

    @model_validator(mode="after")
    def _validate_bounds(self) -> "CostRangeBDT":
        if not (self.min_bdt <= self.likely_bdt <= self.max_bdt):
            raise ValueError("CostRangeBDT requires min_bdt <= likely_bdt <= max_bdt")
        return self
