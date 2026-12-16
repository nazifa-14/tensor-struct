"""HTTP API. Runs are stored as append-only JSON files: an existing run file is never overwritten."""
import json
import os
import re
from functools import lru_cache
from pathlib import Path

import hashlib

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware

from backend.engine import gates, geometry, run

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


@app.get("/api/v1/runs/{run_id}/report")
def get_report(run_id: str):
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


@app.post("/api/v1/buildings/confirm-geometry")
def confirm_geometry(body: dict = Body(...)):
    """Validate a GeometryProposal. The returned geometry_sha256 must accompany the geometry when creating a run."""
    try:
        g = geometry.analyse(body)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    return {"confirmed": True, "geometry_sha256": g["geometry_sha256"], "engine_fields": g["engine_fields"],
            "summary": g["summary"], "proposal": g["proposal"]}


MAX_UPLOAD = 10 * 1024 * 1024
SIGNATURES = {b"\x89PNG\r\n\x1a\n": "image/png", b"\xff\xd8\xff": "image/jpeg", b"%PDF-": "application/pdf"}


@app.post("/api/v1/uploads/validate")
async def validate_upload(request: Request):
    """Check a plan file by its bytes (not its name or declared type). Nothing is stored."""
    data = await request.body()
    if not data:
        raise HTTPException(422, "empty upload")
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "file larger than 10 MB")
    sniffed = next((kind for sig, kind in SIGNATURES.items() if data.startswith(sig)), None)
    if sniffed is None and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        sniffed = "image/webp"
    if sniffed is None:
        raise HTTPException(415, "unsupported file: use PNG, JPEG, WebP or PDF")
    declared = request.headers.get("content-type", "").split(";")[0].strip()
    if declared and declared != "application/octet-stream" and declared != sniffed:
        raise HTTPException(415, f"declared type {declared} does not match file content ({sniffed})")
    return {"ok": True, "content_type": sniffed, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
