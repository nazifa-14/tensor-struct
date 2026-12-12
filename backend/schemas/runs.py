from typing import Any, Literal

from pydantic import BaseModel, Field


class RunSubmitRequestSchema(BaseModel):
    run_kind: Literal["thermal_rc", "optimization", "calibration", "surrogate"] = "thermal_rc"
    weather_sha256: str | None = Field(default=None, min_length=64, max_length=64)
    catalog_version: str | None = None
    seed: int = 42
    payload: dict[str, Any] = Field(default_factory=dict)


class StoredRunSchema(BaseModel):
    run_id: str
    run_kind: str
    input_sha256: str
    output_sha256: str
    weather_sha256: str | None = None
    catalog_version: str
    engine_versions: dict[str, str]
    seed: int
    is_scenario: bool
    scenario_tag: str
    status: str
    payload_json: dict[str, Any]
    result_json: dict[str, Any]
    created_at: str
