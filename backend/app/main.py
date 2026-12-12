from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from backend.schemas.building import BuildingGeometrySummarySchema, GeometryProposalSchema
from backend.schemas.runs import RunSubmitRequestSchema, StoredRunSchema
from backend.services.gates_service import evaluate_g1_to_g4_gates
from backend.services.geometry_service import confirm_and_analyze_geometry
from backend.services.run_store import RunStore


class HealthResponse(BaseModel):
    status: str = "ok"
    service: str = "tensor-struct"


app = FastAPI(title="tensor-struct", version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_default_store: RunStore | None = None


def get_run_store() -> RunStore:
    global _default_store
    if _default_store is None:
        _default_store = RunStore()
    return _default_store


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse()


@app.get("/api/v1/gates")
def get_gates_status() -> dict:
    return evaluate_g1_to_g4_gates()


@app.post("/api/v1/buildings/confirm-geometry", response_model=BuildingGeometrySummarySchema)
def confirm_building_geometry_endpoint(
    building_id: str,
    proposal: GeometryProposalSchema,
) -> BuildingGeometrySummarySchema:
    if not proposal.is_confirmed:
        raise HTTPException(
            status_code=422,
            detail="Unconfirmed geometry proposal rejected server-side (is_confirmed must be true)",
        )
    try:
        return confirm_and_analyze_geometry(proposal, building_id=building_id, confirm=False)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/v1/runs", response_model=StoredRunSchema, status_code=201)
def create_stored_run(req: RunSubmitRequestSchema) -> StoredRunSchema:
    geom_draft = req.payload.get("geometry_draft")
    if isinstance(geom_draft, dict) and not (
        geom_draft.get("isConfirmed") is True or geom_draft.get("is_confirmed") is True
    ):
        raise HTTPException(
            status_code=422,
            detail="Unconfirmed geometry_draft rejected server-side (isConfirmed must be true)",
        )
    store = get_run_store()
    # Persist deterministic run record with input/weather hashes, engine versions, and seed
    return store.create_run(
        run_kind=req.run_kind,
        payload=req.payload,
        result={"accepted": True, "summary": f"Stored {req.run_kind} run"},
        weather_sha256=req.weather_sha256,
        catalog_version=req.catalog_version,
        seed=req.seed,
        status="completed",
    )


@app.get("/api/v1/runs", response_model=list[StoredRunSchema])
def list_stored_runs(limit: int = 50) -> list[StoredRunSchema]:
    return get_run_store().list_runs(limit=limit)


@app.get("/api/v1/runs/{run_id}", response_model=StoredRunSchema)
def get_stored_run(run_id: str) -> StoredRunSchema:
    run = get_run_store().get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")
    return run


@app.get("/api/v1/runs/{run_id}/report")
def get_stored_run_report(run_id: str) -> dict:
    run = get_run_store().get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")
    return {
        "report_version": "1.0",
        "run_id": run.run_id,
        "run_kind": run.run_kind,
        "input_sha256": run.input_sha256,
        "output_sha256": run.output_sha256,
        "weather_sha256": run.weather_sha256,
        "catalog_version": run.catalog_version,
        "engine_versions": run.engine_versions,
        "is_scenario": run.is_scenario,
        "scenario_tag": run.scenario_tag,
        "assumptions": run.payload_json.get("assumptions", ["Standard RC envelope assumptions"]),
        "limitations": run.payload_json.get(
            "limitations", ["Sensible-only cooling; no latent dehumidification modeled"]
        ),
        "uncertainty": run.result_json.get("uncertainty", {"confidence_score": 0.75}),
        "result": run.result_json,
    }
