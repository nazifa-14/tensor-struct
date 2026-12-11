from datetime import date
import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from backend.schemas.common import Archetype

DEFAULT_CATALOG_PATH = Path(__file__).resolve().parents[2] / "data" / "material_catalog.v1.json"


class MaterialCatalogEntry(BaseModel):
    id: str = Field(..., min_length=1, max_length=80)
    name: str = Field(..., min_length=1, max_length=160)
    category: str = Field(..., min_length=1, max_length=64)
    applicable_surfaces: list[Literal["roof", "wall", "window"]] = Field(..., min_length=1)
    applicable_archetypes: list[Archetype] = Field(..., min_length=1)
    u_value_w_m2k: float = Field(..., gt=0.0)
    albedo: float = Field(..., ge=0.0, le=1.0)
    thickness_mm: float = Field(..., gt=0.0)
    base_cost_bdt_per_m2: float = Field(..., ge=0.0)
    regional_cost_bdt_per_m2: dict[str, float] = Field(default_factory=dict)
    source: str = Field(..., min_length=1)
    updated_date: date
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    uncertainty_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    assumptions: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_regional_costs(self) -> "MaterialCatalogEntry":
        for region, cost in self.regional_cost_bdt_per_m2.items():
            if cost < 0:
                raise ValueError(f"Negative regional cost for {region}: {cost}")
        return self


class MaterialCatalog(BaseModel):
    version: str = Field(..., min_length=1)
    currency: Literal["BDT"] = "BDT"
    updated_date: date
    entries: list[MaterialCatalogEntry] = Field(..., min_length=1)

    @model_validator(mode="after")
    def _validate_unique_ids(self) -> "MaterialCatalog":
        ids = [entry.id for entry in self.entries]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate material catalog entry IDs found")
        return self

    def get_by_id(self, material_id: str) -> MaterialCatalogEntry | None:
        for entry in self.entries:
            if entry.id == material_id:
                return entry
        return None


def load_material_catalog(path: Path | None = None) -> MaterialCatalog:
    catalog_path = path or DEFAULT_CATALOG_PATH
    with catalog_path.open("r", encoding="utf-8") as f:
        raw = json.load(f)
    return MaterialCatalog.model_validate(raw)
