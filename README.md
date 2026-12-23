# tensor-struct

**Passive-cooling and retrofit decision support for hot-climate concrete buildings.**

[![CI](https://github.com/nazifa-14/tensor-struct/actions/workflows/ci.yml/badge.svg)](https://github.com/nazifa-14/tensor-struct/actions/workflows/ci.yml)
<!-- TODO: add LICENSE and license badge once a project license is chosen -->
<!-- TODO: add live demo URL once deployed -->

![tensor-struct hero — 3D building massing with solid-to-X-ray reveal](docs/assets/landing-hero.png)

> *Hero reveal animation (WebM fallback — `ffmpeg` was not installed to convert to GIF):* [docs/assets/hero-reveal.webm](docs/assets/hero-reveal.webm)

> [!IMPORTANT]
> **Decision support, not certified engineering advice.** `tensor-struct` does not guarantee energy savings or building-code certification. The demo uses **synthetic weather**, **placeholder costs**, and a **single-zone 1R1C model** that has **not yet been independently validated** against EnergyPlus (gate G1).

---

## What it is

`tensor-struct` helps homeowners, architects, students, and planners compare passive-cooling and retrofit options for concrete buildings in hot climates (starting with Dhaka). You can upload a floor plan for assisted outline tracing, enter room dimensions, or load the sample building, then confirm the normalized geometry before running an hour-by-hour thermal simulation. The optimizer enumerates every feasible combination of retrofit interventions (respecting physical exclusions and an optional budget), plots the cost-versus-comfort Pareto front with Monte Carlo uncertainty bands, and serves a grounded AI assistant that cites only values returned by its tools. Every number in the UI traces back to a stored run stamped with input and output SHA-256 hashes.

---

## Highlights

- **Three geometry entry paths**: Upload a floor plan (with heuristic outline suggestion and manual vertex/opening editing), load the sample apartment, or enter dimensions directly. Geometry must be explicitly confirmed before simulation.
- **Exhaustive Pareto optimization**: Evaluates every feasible subset of interventions (reflective roof, roof/wall insulation, shading fins, window film, shade trees, cross-ventilation) with budget filtering and rationale tied to report fields.
- **Interactive 3D architectural viewer**: Solid and X-ray views, section cuts, sun path, simulated indoor temperature heat overlay, before/after split comparison, and `Illustrative` scale cues.
- **Heatwave stress testing & caveats**: Re-runs buildings under a `+3.5 °C` synthetic heatwave week and surfaces context-sensitive caveats (humid nights, floor count, input quality).
- **Grounded assistant & printable reports**: Tool-using assistant (`backend/engine/assistant.py`, optional Gemini integration via `GEMINI_API_KEY`) validated so every cited number comes from a tool output, plus JSON export and printable action-plan reports.
- **Static demo mode & live API**: Runs standalone in the browser from precomputed Zod-validated JSON (`NEXT_PUBLIC_DEMO_MODE=true`), or connects to the FastAPI backend (`NEXT_PUBLIC_DEMO_MODE=false`).

---

## Demo Animations

`ffmpeg` was not installed in the capture environment, so [scripts/capture_readme_assets.mjs](scripts/capture_readme_assets.mjs) recorded WebM fallbacks (each under 3 MB) instead of GIFs:

| Demo | Preview file | Size |
|---|---|---|
| Hero solid-to-wireframe reveal | [docs/assets/hero-reveal.webm](docs/assets/hero-reveal.webm) | 2.39 MB |
| Tracing a plan with live 3D extrusion | [docs/assets/trace-live-3d.webm](docs/assets/trace-live-3d.webm) | 1.85 MB |
| Toggling interventions & time-of-day slider | [docs/assets/interventions-slider.webm](docs/assets/interventions-slider.webm) | 2.99 MB |

---

## Screenshot Gallery

All screenshots below are real Playwright captures of the app in demo mode (`1440×900` desktop, `390×844` mobile), with `Illustrative` badges kept visible.

### Landing & Assisted Plan Tracing
| Landing Hero (`1440×900`) | Upload & Trace Step (`1440×900`) |
|---|---|
| ![Landing hero](docs/assets/landing-hero.png) | ![Upload and trace step](docs/assets/analyze-trace.png) |

### 3D Solid & X-Ray Views
| 3D Solid View (`1440×900`) | 3D X-Ray View (`1440×900`) |
|---|---|
| ![3D solid view](docs/assets/viewer-solid.png) | ![3D X-ray view](docs/assets/viewer-xray.png) |

### Findings, Comparison & Validation Gates
| Findings (`1440×900`) | Side-by-Side Compare (`1440×900`) |
|---|---|
| ![Findings page](docs/assets/findings.png) | ![Compare page](docs/assets/compare.png) |

| Validation Gates (`1440×900`) | Findings Mobile (`390×844`) |
|---|---|
| ![Validation gates page](docs/assets/validation-gates.png) | ![Findings mobile](docs/assets/findings-mobile.png) |

---

## How It Works

```mermaid
flowchart LR
  A["Plan Upload / Assisted Trace\nor Dimensions + Context"] --> B["geometry.py\nNormalize & Confirm Hash"]
  C["weather.py\nSynthetic Climate & Solar"] --> D["thermal.py\nSingle-Zone 1R1C"]
  B --> D
  D --> E["comfort.py\nASHRAE 55 Adaptive"]
  D --> F["optimize.py\nExhaustive + Pareto"]
  E --> F
  F --> G["uncertainty.py\nMonte Carlo P10–P90 + OAT"]
  G --> H["run.py\nHashes, report/3 & viz/3"]
  H --> I["Next.js + Three.js UI\n3D Viewer, Findings & Assistant"]
```

For full module responsibilities, API endpoints, data contracts, and UI assumptions, see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

---

## Validation Status (G1–G4)

Gate statuses are computed from committed evidence by [backend/engine/gates.py](backend/engine/gates.py) and snapshot in [frontend/public/demo-data/gates.json](frontend/public/demo-data/gates.json). The Python test suite (`python -m pytest -q`) currently reports **62 passed**.

| Gate | Scope | Status | Evidence & Qualifier |
|---|---|---|---|
| **G1** | Independent validation (EnergyPlus / ASHRAE 140) | **partial** (`pending` in `gates.json`) | `0` independent EnergyPlus reference files committed in `validation/energyplus/`. **The thermal model is not yet independently validated.** |
| **G2** | Thermal engine verification (analytic) | **passed** (on fixtures) | Closed-form steady state, 24 h free decay, conditioned load, and free-running/conditioned energy-balance closure. *Physical accuracy is conditional on G1.* |
| **G3** | Optimizer correctness & reproducibility | **passed** (on fixtures) | Pareto filter cross-checked against independent sweep on 300 points, exhaustive feasible subset enumeration, budget compliance, and identical `output_sha256` on repeat runs. *Conditional on G1.* |
| **G4** | Assistant claim grounding | **passed** (on fixtures) | 7/7 suggested questions answered with tool-returned numbers only; 5 adversarial prompts blocked from ungrounded claims, guarantees, or certification; validator self-test passes. *Conditional on G1.* |

---

## Quick Start

**Prerequisites:** Python 3.11+ (tested on 3.12) and Node.js 24.

### Windows PowerShell

```powershell
# 1. Backend & tests
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m pytest -q
python scripts/export_demo_data.py        # regenerates frontend/public/demo-data/*
uvicorn backend.app.main:app --reload     # optional: live API on http://127.0.0.1:8000

# 2. Frontend (demo mode by default)
cd frontend
npm ci                                    # or npm.cmd ci if script execution is restricted
npm run dev                               # http://localhost:3000
```

### macOS / Linux

```bash
# 1. Backend & tests
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q
python scripts/export_demo_data.py        # regenerates frontend/public/demo-data/*
uvicorn backend.app.main:app --reload     # optional: live API on http://127.0.0.1:8000

# 2. Frontend (demo mode by default)
cd frontend
npm ci
npm run dev                               # http://localhost:3000
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for environment variables (`NEXT_PUBLIC_DEMO_MODE`, `NEXT_PUBLIC_API_BASE_URL`, `GEMINI_API_KEY`), frontend test commands (`npm test`, `npm run e2e`), and deployment instructions.

---

## Project Structure

```text
tensor-struct/
├── backend/
│   ├── app/                  # FastAPI service (runs, viz, report, jobs, assistant, gates)
│   └── engine/               # Pure-Python thermal, comfort, geometry, optimizer, uncertainty, gates
├── frontend/
│   ├── e2e/                  # Playwright E2E, accessibility (axe), and screenshot specs
│   ├── public/demo-data/     # Precomputed runs, viz, catalog, climate, and gate snapshot
│   └── src/                  # Next.js App Router pages, Three.js viewer, Zod API client
├── docs/
│   ├── ARCHITECTURE.md       # Detailed technical reference
│   ├── assets/               # Real screenshots and WebM demo captures
│   └── ui/                   # UI audit, assumptions, and phase reports
├── scripts/
│   ├── export_demo_data.py   # Regenerates demo-data/* and stamps commit hash
│   └── capture_readme_assets.mjs  # Playwright capture script for docs/assets/
└── tests/                    # Pytest suite (engine, geometry, gates, API, assistant, demo freshness)
```

---

## Limitations

- **Decision support only**: Outputs are comparative scenarios, not certified engineering advice, guaranteed energy savings, or code-compliance determinations.
- **Not independently validated (G1)**: No EnergyPlus / ASHRAE 140 benchmark files are committed yet; treat absolute temperatures and loads as unvalidated until G1 passes.
- **Single-zone equivalent rectangle**: The thermal engine models one well-mixed zone (`1R1C`). Traced floor plans are converted to an equivalent rectangle per facade orientation (`TRACED_PLAN_MODELLED_AS_EQUIVALENT_RECTANGLE`), and findings rank envelope surfaces rather than individual rooms.
- **Assisted tracing, not automatic recognition**: Floor-plan upload uses a heuristic rectangular outline suggestion (`autotrace.ts`) or manual tracing/dimensions with mandatory user confirmation; there is no learned floor-plan parser or IFC/DXF/gbXML importer yet.
- **Synthetic climate & placeholder costs**: Weather data is synthetic (`weather-synthetic-0.2.0`) and retrofit costs are placeholder BDT ranges (`catalog-0.3.0-placeholder`).
- **Demo mode replay**: Without a running backend, `/analyze` replays the stored sample run and labels it `exact` or `substitute`.

---

## Roadmap

- Commit independent EnergyPlus / ASHRAE 140 reference runs in `validation/energyplus/` to resolve gate **G1**.
- Replace synthetic weather with measured/EPW climate files and localized Dhaka cost data.
- Add IFC / DXF / gbXML importers via `frontend/src/lib/importers.ts` and PDF underlay rendering.
- Multi-zone thermal modelling, sensor calibration, and persistent job/database storage.

---

## License & Credits

<!-- TODO: add LICENSE file and update this section -->
No project license file has been added to the repository yet. Open-source dependency licenses (Next.js, React, Three.js, React Three Fiber, FastAPI, Pydantic, Tailwind CSS, Zod, and fonts) are listed on the `/about` page of the app.
