"""HTTP API. Runs are stored as append-only JSON files: an existing run file is never overwritten."""
import hashlib
import json
import os
import re
import uuid
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware

from backend.engine import assistant, gates, geometry, run, weather

DATA_DIR = Path(os.environ.get("TENSOR_DATA_DIR", Path(__file__).resolve().parents[2] / "data"))
RUN_ID = re.compile(r"^[0-9a-f]{12}$")

app = FastAPI(title="tensor-struct", version="0.3.0")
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


def _store(report, viz):
    for kind, doc in (("runs", report), ("viz", viz)):
        path = _path(kind, report["run_id"])
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with open(path, "x", encoding="utf-8") as f:  # "x": append-only, never overwrite a stored run
                json.dump(doc, f)
        except FileExistsError:
            pass  # same input hash, so the stored run is the same result


@app.post("/api/v1/runs", status_code=201)
def create_run(body: dict = Body(...)):
    """Synchronous run (kept for scripts and tests); the UI uses /api/v1/jobs."""
    try:
        report, viz = run.analyze(body)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    _store(report, viz)
    return _read("runs", report["run_id"])


# shortcut: in-process queue, lost on restart and not shared across instances; move to Redis + a worker (E3) for production
EXECUTOR = ThreadPoolExecutor(max_workers=2)
JOBS: dict[str, dict] = {}


@app.post("/api/v1/jobs", status_code=202)
def create_job(body: dict = Body(...)):
    """Queue a run; poll GET /api/v1/jobs/{job_id} for the stage and progress the engine reports."""
    try:
        run.validate_input(body)  # fail fast on bad input, before queueing
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    job_id = uuid.uuid4().hex[:12]
    job = JOBS[job_id] = {"job_id": job_id, "status": "queued", "stage": None, "progress": 0.0, "run_id": None, "error": None}

    def work():
        def progress(stage, fraction):
            job.update(status="running", stage=stage, progress=round(fraction, 2))
        try:
            report, viz = run.analyze(body, progress=progress)
            _store(report, viz)
            job.update(status="done", stage="done", progress=1.0, run_id=report["run_id"])
        except Exception as e:  # noqa: BLE001 - reported to the client instead of lost in a worker thread
            job.update(status="failed", error=str(e))

    EXECUTOR.submit(work)
    return job


@app.get("/api/v1/jobs/{job_id}")
def get_job(job_id: str):
    if job_id not in JOBS:
        raise HTTPException(404, "job not found")
    return JOBS[job_id]


@app.get("/api/v1/runs/{run_id}/assistant")
def assistant_suggested(run_id: str):
    return assistant.suggested_answers(_read("runs", run_id))


@app.post("/api/v1/runs/{run_id}/assistant")
def ask_assistant(run_id: str, body: dict = Body(...)):
    """Grounded answer about a stored run. Set ASSISTANT_ENGINE=claude to phrase answers with Claude (validated, with fallback)."""
    question = body.get("question") if isinstance(body, dict) else None
    if not isinstance(question, str) or not 1 <= len(question.strip()) <= 2000:
        raise HTTPException(422, "question must be 1-2000 characters")
    report = _read("runs", run_id)
    if os.environ.get("ASSISTANT_ENGINE") == "claude":
        import anthropic
        return assistant.answer_llm(report, question, anthropic.Anthropic())
    return assistant.answer(report, question)


@app.get("/api/v1/climate")
def climate(scenario: str = "typical_hot_season"):
    if scenario not in weather.SCENARIOS:
        raise HTTPException(422, f"scenario must be one of {weather.SCENARIOS}")
    return climate_payload(scenario)


@lru_cache(maxsize=4)
def climate_payload(scenario):
    w = weather.generate(scenario=scenario)
    t, rh = w["t_out"], w["rh"]
    days = range(len(t) // 24)
    return {"summary": weather.summary(w), "provenance": w["provenance"],
            "daily": {"t_max": [round(max(t[d * 24:(d + 1) * 24]), 1) for d in days],
                      "t_min": [round(min(t[d * 24:(d + 1) * 24]), 1) for d in days],
                      "rh_max": [round(max(rh[d * 24:(d + 1) * 24])) for d in days],
                      "rh_min": [round(min(rh[d * 24:(d + 1) * 24])) for d in days]}}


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
