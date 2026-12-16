# tensor-struct

Thermal retrofit decision support for hot-climate concrete buildings. It simulates a building hour by hour,
tries every combination of retrofit interventions, and shows cost against comfort (or cooling energy) with
uncertainty bands. Every number in the UI comes from a stored run identified by input and output hashes.

> Decision support only. The demo uses **synthetic weather**, **placeholder costs** and a single-zone model
> that has **not yet been independently validated** (gate G1). The live gate status is on the `/validation` page.

## Quick start

```bash
# backend (Python 3.11)
python -m venv .venv
.venv/Scripts/activate            # Windows; use .venv/bin/activate elsewhere
pip install -r requirements.txt
python -m pytest -q               # engine, gate and API tests
python scripts/export_demo_data.py  # writes frontend/public/demo-data/*
uvicorn backend.app.main:app --reload   # optional: live API on :8000

# frontend (Node 24)
cd frontend
npm ci
npm run dev                       # http://localhost:3000, demo mode by default
```

Re-run `scripts/export_demo_data.py` after any change to engines, catalog or gates.

## Layout

| Path | What |
|---|---|
| `backend/engine/weather.py` | Synthetic hot-season climate and solar geometry (flagged in every run) |
| `backend/engine/thermal.py` | Single-zone 1R1C model, implicit Euler, free-running or conditioned |
| `backend/engine/comfort.py` | ASHRAE 55 adaptive comfort, 80% upper limit |
| `backend/engine/optimize.py` | Exhaustive package enumeration and Pareto filter |
| `backend/engine/uncertainty.py` | Monte Carlo P10/P50/P90 for Pareto packages |
| `backend/engine/run.py` | Input validation, orchestration, hashes, `report/1` and `viz/1` exports |
| `backend/engine/gates.py` | G1–G4 evaluation from evidence (G1 reads `validation/energyplus/*.json`) |
| `backend/engine/catalog.json` | Interventions with placeholder cost ranges |
| `backend/app/main.py` | FastAPI: `/healthz`, `/api/v1/runs`, `/runs/{id}`, `/runs/{id}/viz`, `/gates`, `/catalog` |
| `scripts/export_demo_data.py` | Exports runs, viz, catalog and a commit-stamped gate snapshot for the demo |
| `frontend/src/lib/api.ts` | The one data-source switch (demo JSON vs live API), Zod-validated |
| `frontend/src/lib/meshSpec.ts` | Pure building-to-mesh geometry for the 3D view (unit tested) |

## Deploying the demo

Vercel (or Netlify): root directory `frontend`, env `NEXT_PUBLIC_DEMO_MODE=true`. No backend is needed in demo
mode. For live mode set `NEXT_PUBLIC_DEMO_MODE=false` and `NEXT_PUBLIC_API_BASE_URL`, and run the API on a
long-lived Python host with `CORS_ORIGINS` set to the frontend origin.

## Status against the remaining-work plan

Done in this first pass: A1–A6, A9, A10; B0 tokens and motifs; B1 nav, footer and status chip; B2 landing;
B3 runs list, results dashboard, validation and methodology pages; B4.1–B4.3, B4.6, B4.10, and parts of B4.4,
B4.5 and B4.8; D1 gate qualifiers.

Not started: A7/A8 (deploying needs your Vercel account), the analyze wizard, compare, reports and PDF export,
the assistant (G4), Morris sensitivity, Track C (EnergyPlus), D2–D10, Track E and most of Track F.
