from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from backend.schemas.runs import RunSubmitRequestSchema, StoredRunSchema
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


@app.post("/api/v1/runs", response_model=StoredRunSchema, status_code=201)
def create_stored_run(req: RunSubmitRequestSchema) -> StoredRunSchema:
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
