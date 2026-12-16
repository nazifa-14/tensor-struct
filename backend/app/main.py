"""HTTP API. Runs are stored as append-only JSON files: an existing run file is never overwritten."""
import json
import os
import re
from functools import lru_cache
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from backend.engine import gates, run

DATA_DIR = Path(os.environ.get("TENSOR_DATA_DIR", Path(__file__).resolve().parents[2] / "data"))
RUN_ID = re.compile(r"^[0-9a-f]{12}$")

app = FastAPI(title="tensor-struct", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.environ.get("CORS_ORIGINS", "http://localhost:3000").split(",") if o.strip()],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


def _path(kind, run_id):
    if not RUN_ID.match(run_id):
        raise HTTPException(404, "run not found")
    return DATA_DIR / kind / f"{run_id}.json"


def _read(kind, run_id):
    path = _path(kind, run_id)
    if not path.exists():
        raise HTTPException(404, "run not found")
    return json.loads(path.read_text(encoding="utf-8"))


@app.get("/healthz")
@app.get("/health")
def healthz():
    return {"status": "ok"}


@app.get("/api/v1/runs")
def list_runs():
    files = sorted((DATA_DIR / "runs").glob("*.json")) if (DATA_DIR / "runs").exists() else []
    rows = [run.summarize(json.loads(f.read_text(encoding="utf-8"))) for f in files]
    return sorted(rows, key=lambda r: r["created_at"], reverse=True)


@app.get("/api/v1/runs/{run_id}")
def get_run(run_id: str):
    return _read("runs", run_id)


@app.get("/api/v1/runs/{run_id}/viz")
def get_viz(run_id: str):
    return _read("viz", run_id)


@lru_cache(maxsize=1)
def _gates():
    return gates.evaluate(source="live")


@app.get("/api/v1/gates")
def get_gates():
    return _gates()


@app.get("/api/v1/catalog")
def get_catalog():
    return run.CATALOG


@app.post("/api/v1/runs", status_code=201)
def create_run(body: dict = Body(...)):
    # shortcut: runs synchronously in the request (about 1 s at default size); move to a durable queue (E3) before real traffic
    try:
        report, viz = run.analyze(body)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    for kind, doc in (("runs", report), ("viz", viz)):
        path = _path(kind, report["run_id"])
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with open(path, "x", encoding="utf-8") as f:  # "x": append-only, never overwrite a stored run
                json.dump(doc, f)
        except FileExistsError:
            pass  # same input hash, so the stored run is the same result
    return _read("runs", report["run_id"])
