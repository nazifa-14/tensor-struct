from pydantic import BaseModel, Field

from .common import Archetype, CostRangeBDT, UncertaintyMetadata


class InterventionSchema(BaseModel):
    code: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=160)
    category: str = Field(..., min_length=1, max_length=64)
    material_id: str | None = None
    cost_per_m2: CostRangeBDT
    fixed_cost: CostRangeBDT | None = None
    target_u_value_w_m2k: float | None = Field(default=None, gt=0.0)
    solar_reflectance_frac: float | None = Field(default=None, ge=0.0, le=1.0)
    estimated_cooling_reduction_pct: float = Field(..., ge=0.0, le=100.0)
    applicable_archetypes: list[Archetype] = Field(..., min_length=1)
    uncertainty: UncertaintyMetadata
