# tensor-struct

Passive-cooling and retrofit decision support for hot-climate concrete buildings. Trace a floor plan, simulate the
building hour by hour, try every combination of retrofit interventions, and compare cost against comfort (or cooling
energy) with uncertainty bands. Every number in the UI comes from a stored run identified by input and output hashes.

> Decision support, not certified engineering advice. The demo uses **synthetic weather**, **placeholder costs** and a
> single-zone model that has **not yet been independently validated** (gate G1). Live gate status: `/validation`.

## Quick start

```bash
# backend (Python 3.11)
python -m venv .venv
.venv/Scripts/activate            # Windows; use .venv/bin/activate elsewhere
pip install -r requirements.txt
python -m pytest -q               # engine, geometry, gate, API and demo-data freshness tests
python scripts/export_demo_data.py  # writes frontend/public/demo-data/*
uvicorn backend.app.main:app --reload   # optional: live API on :8000

# frontend (Node 24)
cd frontend
npm ci
npm run dev                       # http://localhost:3000, demo mode by default
```

## Frontend

**Modes.** One data-source switch, `frontend/src/lib/api.ts`, validates every payload with Zod.

| Variable | Meaning |
|---|---|
| `NEXT_PUBLIC_DEMO_MODE` | `true` (default): read `public/demo-data/*.json`, no backend. `false`: call the API. |
| `NEXT_PUBLIC_API_BASE_URL` | API origin for live mode, e.g. `https://api.example.com` (no trailing slash). |
| `NEXT_PUBLIC_GITHUB_URL` | Optional repository link in the nav and footer. |
| `NEXT_PUBLIC_AUTH_ENABLED` | Shows the stub Sign in item and `/login`. No authentication exists yet. |

Copy `frontend/.env.example` to `.env.local` to set them.

**Regenerating demo data.** Run `python scripts/export_demo_data.py` after any change to engines, catalog or gates,
from a clean working tree so the gate snapshot is stamped with the right commit. `tests/test_demo_data.py` fails in CI
when the engine versions in the export do not match the code.

**Routes.** Marketing layout: `/`, `/methodology`, `/about`. App shell: `/analyze`, `/runs`, `/runs/[id]`, `/compare`,
`/viewer`, `/reports`, `/reports/[id]`, `/validation`, `/catalog`, `/design` (tokens and components). `/login` is a stub
behind the auth flag.

**Tests.**

```bash
npm test          # unit: mesh generator (window area = engine WWR), geometry mirror, tracing helpers
npm run e2e       # Playwright: analyze flow, findings toggles, report export, overflow at 390/820/1440, axe
npm run screens   # screenshot sweep: SCREENS=<folder> npm run screens -> docs/ui/screens/<folder>
```

Design notes, assumptions and screenshots live in `docs/ui/` (`AUDIT.md`, `ASSUMPTIONS.md`, `REPORT.md`, `screens/`).

## Layout

| Path | What |
|---|---|
| `backend/engine/weather.py` | Synthetic hot-season climate and solar geometry (flagged in every run) |
| `backend/engine/geometry.py` | Traced-plan validation, facade classification, confirm hash |
| `backend/engine/thermal.py` | Single-zone 1R1C model with per-surface heat flows, free-running or conditioned |
| `backend/engine/comfort.py` | ASHRAE 55 adaptive comfort, 80% upper limit |
| `backend/engine/optimize.py` | Exhaustive package enumeration and Pareto filter |
| `backend/engine/uncertainty.py` | Monte Carlo P10/P50/P90 and one-at-a-time sensitivity |
| `backend/engine/run.py` | Input validation, orchestration, hashes, `report/2` and `viz/2` exports |
| `backend/engine/gates.py` | G1–G4 evaluation from evidence (G1 reads `validation/energyplus/*.json`) |
| `backend/app/main.py` | FastAPI: health, runs, report, viz, gates, catalog, confirm-geometry, uploads/validate |
| `scripts/export_demo_data.py` | Demo runs, viz, catalog, sample plan and a commit-stamped gate snapshot |
| `frontend/src/lib/meshSpec.ts` | Pure procedural architecture for the 3D view (unit tested) |
| `frontend/src/components/three/` | Scene, merged geometry builder, viewer with X-ray, section, presets |
| `frontend/src/lib/importers.ts` | Extension point for IFC/DXF/gbXML import and automatic plan detection (none yet) |

## Deploying the demo

Vercel (or Netlify): root directory `frontend`, env `NEXT_PUBLIC_DEMO_MODE=true`. No backend is needed in demo
mode. For live mode set `NEXT_PUBLIC_DEMO_MODE=false` and `NEXT_PUBLIC_API_BASE_URL`, and run the API on a
long-lived Python host with `CORS_ORIGINS` set to the frontend origin. No Docker.
