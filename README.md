# tensor-struct

Climate-adaptive building intelligence for physics-based thermal simulation and budget-aware passive-cooling optimization, tailored to South Asian / Bangladesh building stock (`apartment`, `classroom`, `office`, `commercial`).

## Architecture & Module Boundaries

- **`engines/` (Pure Python)**: Zero imports from `backend/`, `frontend/`, DB, or web/HTTP layers.
  - `engines/climate/`: EPW parser & validator (`WeatherProvenance` with `source`, `period`, `weather_sha256`, `license`, explicit `missing_flags`), local `WeatherCache`, `pvlib` solar geometry & POA irradiance, and delta scenario morphing tagged `scenario_not_forecast`.
  - `engines/site/`: Horizon/overhang shading exposure, microclimate natural-ventilation suitability flags (`VENT_HIGH_OUTDOOR_TEMP`, `VENT_POOR_AQI`, `VENT_HIGH_NOISE`, `VENT_HIGH_HUMIDITY`), and `compute_wind_stack_ach` with occupant `window_open_frac`.
  - `engines/geometry/`: Closed-polygon & opening validators, `GeometryProposal` vs. `ConfirmedBuildingGeometry` confirmation gate, area/volume/WWR (`_frac` and `_pct`), symmetric thermal adjacency graph, and surface exposure classification.
  - `engines/thermal_rc/` & `engines/comfort/`: Deterministic implicit 1R1C and 2R2C (`simulate_multinode_rc_zone`) thermal + moisture solvers, ASHRAE 140/BESTEST-style benchmark runner (`cvrmse_pct`, `nmbe_pct`), ASHRAE 55 adaptive comfort with setpoint fallback above `33.5 °C` (`ASHRAE55_EXCEEDS_33_5_DEGC_SETPOINT_FALLBACK`), and strict free-running vs. conditioned honesty (`total_cooling_kwh=None` without cooling equipment).
  - `engines/interventions/` & `engines/optimization/`: Catalog-to-RC parameter deltas, applicability checks, exact portfolio enumeration, deterministic NSGA-II Pareto selection, and robust multi-scenario evaluation (`worst_case`, `percentile` P90, `regret_spread`) incorporating `window_open_frac` draws and `MIXED_ADAPTIVE_AND_SETPOINT_FALLBACK_COMFORT` warnings.
  - `engines/uncertainty/` & `engines/sensitivity/`: Deterministic-seeded Monte Carlo quantile evaluation (including `window_open_frac_bounds`) and 4-level Morris elementary-effects screening.
  - `engines/calibration/` & `engines/surrogates/`: Sensor CSV ingestion (no silent interpolation), grid-Bayesian 3-parameter calibration with held-out Guideline 14 metrics (`rmse_degc`, `mae_degc`, `cvrmse_pct`, `nmbe_pct`), ridge surrogate with `TrainingDomainBounds`, and Gate G3 mandatory physics re-check on OOD/top-candidate/stale `engine_version`.
  - `engines/floorplan_cv/`: Occupancy-grid geometry parser (`parse_occupancy_grid_geometry`) with scale/ambiguity flags and held-out area evaluation (`evaluate_floorplan_against_ground_truth`).
- **`backend/`**: FastAPI + Pydantic v2 schemas, thin orchestration services, versioned catalog loader (`data/material_catalog.v1.json`), SQLAlchemy/GeoAlchemy2 + Alembic models, immutable `RunStore`, `LocalJobQueue`, and G4 task-agent layer (`backend/agent/`).
- **`frontend/`**: Next.js + TypeScript UI (creamy beige `#F7F3EB` theme) wired to `/api/v1/runs` and `/api/v1/gates`, including `GeometryEditor`, JSON/HTML engineering report export, and an illustrative-badged `BuildingDemo3D` preview (containing no fabricated simulation numbers when unbacked by stored runs).

## Units, Cost Bands & Provenance Conventions

- **Unit Suffixes**: `_m`, `_m2`, `_m3`, `_deg`, `_degc` (absolute), `_k_delta` (deltas/degree-days), `_frac` (`0.0–1.0`), `_pct` (`0.0–100.0`), `_w`, `_kw`, `_kwh`, `_w_m2`, `_w_m2k`, `_ach`, `_kg_kg`, `_bdt`.
- **Cost Ranges (`CostRangeBDT`)**: `min_bdt <= likely_bdt <= max_bdt` with `source`, `updated_date`, `region`, and `price_basis`.
- **Scenario Tagging**: Morphed climate and optimization outputs are explicitly tagged `is_scenario=True` and `scenario_tag="scenario_not_forecast"`.

## Run Store, Job Queue & API Endpoints

- **Immutable Run Store (`backend/services/run_store.py`)**: Persists `run_id`, `input_sha256`, `output_sha256`, `weather_sha256`, `catalog_version`, `engine_versions`, `seed`, and `result_json`. Defaults to local SQLite (`data/tensorstruct_runs.db`) in WAL mode (`busy_timeout=5000ms`) with ORM `before_update` guards and SQLite `BEFORE UPDATE` / `BEFORE DELETE` triggers on `simulation_runs`. `rerun_and_compare()` verifies deterministic re-execution. Postgres/PostGIS migrations are managed via `backend/alembic/`.
- **Local Job Queue (`LocalJobQueue`)**: In-process `ThreadPoolExecutor` queue (no Docker/Redis required). Non-durable: in-flight tasks are lost on process restart; multi-user deployments should use Redis + Celery/arq.
- **FastAPI Endpoints (`backend/app/main.py`)**:
  - `GET /health`
  - `GET /api/v1/gates` — artifact-backed `G1`–`G4` gate status (`passed` / `partial` / `pending` / `unverified`)
  - `POST /api/v1/runs`, `GET /api/v1/runs`, `GET /api/v1/runs/{run_id}`, `GET /api/v1/runs/{run_id}/report`
  - `POST /api/v1/buildings/confirm-geometry` — server-side `is_confirmed` enforcement (`422` when unconfirmed)
  - `POST /api/v1/uploads/validate` — enforces `1 MB` limit (`413`) and `.epw`/`.csv`/`.json` extensions (`415`)
  - **API Hygiene**: `InMemoryRateLimiter` (`429` on write/upload endpoints) and configurable `TENSORSTRUCT_CORS_ORIGINS` (`GET`/`POST`, `Content-Type`).

## G4 Task-Agent Guard (`backend/agent/`)

- `AgentToolRegistry` + `AgentSession` enforce tool allow-lists, step budgets (`max_steps`), and time budgets (`max_seconds`).
- `run_g4_agent_loop` executes `tool call -> structured claims (run_id + field_path) -> verify_structured_claims (including detect_ungrounded_prose_numbers) -> bounded retry -> deterministic build_plain_data_summary fallback`.
- `sanitize_untrusted_text` / `sanitize_untrusted_payload` strip control characters and prompt-injection directives from tool inputs/outputs, sensor CSVs, and floor-plan labels.

## Validation Gate Status & Known Limitations

- **Gate `G1` (`partial`)**: Synthetic BESTEST-style suite (`data/benchmarks/bestest_suite.v1.json`, including held-out `BESTEST-HELD-OUT-900-CTRL`) passes, but `is_independent_energyplus` is `false` until genuine independent EnergyPlus reference outputs are present.
- **Gate `G2` (`passed`)**: Exact vs. NSGA-II Pareto parity, `CostRangeBDT` bounds, and `worst_case`/`percentile`/`regret_spread` robust modes verified.
- **Gate `G3` (`passed`)**: Mandatory RC physics re-check on OOD, high-uncertainty, top-candidate, and stale `engine_version` across `1R1C` and `2R2C`.
- **Gate `G4` (`passed`)**: Tool allow-list, budgets, structured claim verification, prose-number checks, and deterministic plain-data fallback verified.
- **Data & Model Limitations**:
  - `data/material_catalog.v1.json` holds baseline/survey BDT cost bands requiring local contractor verification.
  - `data/samples/dhaka_apartment_sensor_log.csv` is a demo log (`is_real_logger_data: false`), not live field telemetry; sample EPWs are demo slices.
  - `engines/floorplan_cv/` parses occupancy grids; no raster image-to-grid computer vision model is bundled.
  - Conditioned thermal simulations model sensible cooling only; latent coil dehumidification is not modeled.
  - `backend/pyproject.toml` uses `>=` minimum bounds; freeze with `pip freeze` for reproducible release environments.

## Local Setup & Verification (No Docker)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e "backend[dev]"
.\.venv\Scripts\pytest.exe -q --tb=short
.\.venv\Scripts\python.exe scripts/run_golden_benchmarks.py
```
