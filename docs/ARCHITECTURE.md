# Architecture and Technical Reference

Detailed technical architecture, data contracts, engine layout, frontend modes, testing, and deployment notes for `tensor-struct`. For the project overview and quick start, see [README.md](../README.md).

> [!NOTE]
> `tensor-struct` is a decision-support tool, not certified engineering advice. It uses **synthetic weather**, **placeholder costs**, and a **single-zone 1R1C thermal model** that has **not yet been independently validated** against EnergyPlus (gate G1).

---

## System Overview

```mermaid
flowchart LR
  Input["Floor Plan / Dimensions\n+ Context"] --> Geom["geometry.py\nNormalize & Confirm Hash"]
  Weather["weather.py\nSynthetic Climate & Solar"] --> Thermal["thermal.py\nSingle-Zone 1R1C"]
  Geom --> Thermal
  Thermal --> Comfort["comfort.py\nASHRAE 55 Adaptive"]
  Thermal --> Opt["optimize.py\nExhaustive + Pareto"]
  Comfort --> Opt
  Opt --> Unc["uncertainty.py\nMonte Carlo + OAT"]
  Unc --> Run["run.py\nHashes, report/3, viz/3"]
  Run --> API["FastAPI / Demo JSON\nZod-validated in api.ts"]
  API --> UI["Next.js + Three.js\n3D Viewer, Findings, Reports"]
```

---

## Repository Layout

| Path | Responsibility |
|---|---|
| `backend/engine/weather.py` | Synthetic hot-season climate (temperature, humidity, solar, wind) and solar geometry; flagged in every run. |
| `backend/engine/geometry.py` | Traced-plan validation, facade classification, equivalent-rectangle conversion, and confirm hash. |
| `backend/engine/thermal.py` | Single-zone 1R1C model with per-surface heat flows, free-running or conditioned operation. |
| `backend/engine/comfort.py` | ASHRAE 55 adaptive comfort model (80% upper acceptability limit). |
| `backend/engine/optimize.py` | Exhaustive feasible package enumeration (respecting catalog exclusions) and Pareto frontier filter. |
| `backend/engine/uncertainty.py` | Monte Carlo P10/P50/P90 uncertainty bands and one-at-a-time (OAT) sensitivity analysis. |
| `backend/engine/assistant.py` | Grounded tool-using assistant over stored runs; validates that every cited number comes from a tool output, with optional Gemini REST integration (`GEMINI_API_KEY`). |
| `backend/engine/run.py` | Input validation, orchestration, input/output SHA-256 hashes, `report/3` and `viz/3` exports, and context caveats. |
| `backend/engine/gates.py` | G1–G4 gate evaluation computed from evidence (`G1` reads `validation/energyplus/*.json`). |
| `backend/engine/catalog.json` | Retrofit intervention catalog (`catalog-0.3.0-placeholder`) with applicability, exclusions, maintenance, and limitations. |
| `backend/app/main.py` | FastAPI service: health, runs, report, viz, gates, catalog, confirm-geometry, uploads/validate, jobs, climate, and assistant endpoints. |
| `scripts/export_demo_data.py` | Exports demo runs, `viz`, `catalog`, sample plan, climate files, assistant answers, and a commit-stamped gate snapshot to `frontend/public/demo-data/`. |
| `frontend/src/lib/api.ts` | Single data-source switch (demo JSON vs. live API) with Zod schema validation on every payload. |
| `frontend/src/lib/meshSpec.ts` | Pure procedural architecture generator for the 3D view (unit-tested for WWR and surface area parity). |
| `frontend/src/lib/autotrace.ts` | Heuristic image-based rectangular outline suggestion with confidence score and mandatory user confirmation. |
| `frontend/src/lib/importers.ts` | Extension point for future IFC/DXF/gbXML import and automatic plan detection (none implemented yet). |
| `frontend/src/components/three/` | React Three Fiber scene, merged geometry builder, X-ray clipping, section cut, sun path, airflow arrows, and presets. |

### Engine Versions (Current Snapshot)

From `frontend/public/demo-data/gates.json`:
- `weather`: `weather-synthetic-0.2.0`
- `geometry`: `geometry-0.1.0`
- `thermal`: `thermal-1r1c-0.3.0`
- `comfort`: `comfort-ashrae55-adaptive-0.1.0`
- `optimizer`: `optimizer-enumerate-0.3.0`
- `uncertainty`: `uncertainty-mc-oat-0.2.0`
- `catalog`: `catalog-0.3.0-placeholder`

---

## Backend & API

The FastAPI backend (`backend/app/main.py`) exposes:
- Health: `GET /healthz`, `GET /health`
- Runs & Reports: `GET/POST /api/v1/runs`, `GET /api/v1/runs/{id}`, `GET /api/v1/runs/{id}/viz`, `GET /api/v1/runs/{id}/report`
- Geometry & Uploads: `POST /api/v1/confirm-geometry`, `POST /api/v1/uploads/validate` (byte-sniffed file validation)
- Jobs & Climate: `POST /api/v1/jobs`, `GET /api/v1/jobs/{id}` (in-process background execution with stage progress), `GET /api/v1/climate`
- Assistant: `GET/POST /api/v1/runs/{id}/assistant`
- Metadata: `GET /api/v1/gates`, `GET /api/v1/catalog`

### Regenerating Demo Data

Run `python scripts/export_demo_data.py` after any change to engines, catalog, or gates—ideally from a clean working tree so `gates.json` is stamped with the exact commit. `tests/test_demo_data.py` fails in CI when the engine versions in the export do not match the Python code.

---

## Frontend Architecture

### Data Modes & Environment Variables

`frontend/src/lib/api.ts` switches between static demo JSON and the live FastAPI backend, validating every response with Zod. Copy `frontend/.env.example` to `frontend/.env.local` to configure:

| Variable | Meaning |
|---|---|
| `NEXT_PUBLIC_DEMO_MODE` | `true` (default): read `public/demo-data/*.json`, no backend required. `false`: call the live API. |
| `NEXT_PUBLIC_API_BASE_URL` | API origin for live mode, e.g. `https://api.example.com` (no trailing slash). |
| `NEXT_PUBLIC_GITHUB_URL` | Optional repository link shown in the navigation bar and footer. |
| `NEXT_PUBLIC_AUTH_ENABLED` | Shows the stub Sign in item and `/login`. No authentication logic exists yet. |

### Routes

- **Marketing layout**: `/`, `/methodology`, `/about`
- **App shell**: `/analyze`, `/runs`, `/runs/[id]`, `/compare`, `/viewer`, `/reports`, `/reports/[id]`, `/validation`, `/catalog`, `/design` (tokens and component library)
- **Stub**: `/login` (hidden behind `NEXT_PUBLIC_AUTH_ENABLED`)

### Modeling & UI Assumptions

1. **Single-zone 1R1C & equivalent rectangle**: Traced plans are converted to an equivalent rectangle with matching facade lengths per orientation and traced window-to-wall ratios (`TRACED_PLAN_MODELLED_AS_EQUIVALENT_RECTANGLE`). The 3D view renders the traced shape as schematic massing.
2. **Problem surfaces, not rooms**: Because a single-zone model cannot rank rooms, findings rank envelope surfaces (roof, walls/windows per facade, ventilation, internal gains) by net heat gain during problem hours.
3. **Demo-mode replay**: Without a live backend, `/analyze` replays the stored sample run, labelled `exact` only when the confirmed geometry and context match the stored sample inputs, and `substitute` otherwise.
4. **Illustrative elements**: Massing extras (stair core, plant box, parapet, plinth, projecting slabs), shade trees, and scale figures carry `Illustrative` badges and do not alter the simulated thermal envelope. Airflow arrows indicate magnitude only (wind direction is not modelled).
5. **PDF uploads**: PDFs pass upload byte validation, but no PDF renderer is bundled for underlay tracing; users are prompted to export the page as an image.

For full UI audit history and phase notes, see:
- [docs/ui/AUDIT.md](ui/AUDIT.md)
- [docs/ui/ASSUMPTIONS.md](ui/ASSUMPTIONS.md)
- [docs/ui/REPORT.md](ui/REPORT.md)
- [docs/COOLBUILD_CHANGES.md](COOLBUILD_CHANGES.md)

---

## Testing

### Backend (Python)

```bash
python -m pytest -q
```

Covers thermal engine closed-form checks, geometry normalization and confirm hashes, G1–G4 gate evaluation, optimizer exhaustiveness and Pareto filtering, assistant grounding and refusal/fallback behavior, FastAPI endpoints, and demo-data freshness.

### Frontend (Node / Playwright)

```bash
cd frontend
npm test          # unit tests: mesh generator (WWR parity), geometry mirror, tracing helpers, Zod contracts
npm run lint      # ESLint
npm run typecheck # TypeScript (tsc --noEmit)
npm run e2e       # Playwright: analyze flows, findings toggles, report export, overflow at 390/820/1440 px, axe
npm run screens   # screenshot sweep: SCREENS=<folder> npm run screens -> docs/ui/screens/<folder>
```

---

## Deployment

- **Demo mode** (Vercel or Netlify): Set root directory to `frontend` and `NEXT_PUBLIC_DEMO_MODE=true`. No backend is required.
- **Live mode**: Set `NEXT_PUBLIC_DEMO_MODE=false` and `NEXT_PUBLIC_API_BASE_URL` on the frontend, and run the FastAPI app (`uvicorn backend.app.main:app`) on a long-lived Python host with `CORS_ORIGINS` set to the frontend origin.
