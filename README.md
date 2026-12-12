# tensor-struct

Climate-adaptive building intelligence for physics-based thermal simulation and budget-aware passive-cooling optimization (Bangladesh / South Asian building stock: `apartment`, `classroom`, `office`, `commercial`).

## Architecture
- `engines/`: Pure Python physics, climate, site, geometry, and comfort modules. Zero imports from `backend/`, `frontend/`, DB, or web/HTTP layers.
  - Model roles: **RC Thermal Network** (production), **EnergyPlus** (offline reference/calibration), **Surrogate** (search pre-filter with mandatory RC re-check).
- `backend/`: FastAPI + Pydantic v2 schemas, thin orchestration services, versioned catalog loader, and SQLAlchemy/GeoAlchemy2 models + Alembic.
- `frontend/`: Minimal Next.js + TypeScript placeholder (Phase 6).
- `data/`: Versioned material & passive-cooling catalog (`material_catalog.v1.json`) and sample EPW climate data.

## Units, Provenance & Honesty Rules
- **Explicit units**: `_m`, `_m2`, `_m3`, `_deg`, `_degc` (absolute), `_k_delta` (deltas/degree-days), `_frac` (`0.0–1.0`), `_pct` (`0.0–100.0`), `_w`, `_kw`, `_kwh`, `_w_m2`, `_w_m2k`, `_ach`, `_kg_kg`, `_bdt`.
- **Cost bands & provenance**: `min_bdt <= likely_bdt <= max_bdt` with `source`, `updated_date`, `region`, `price_basis`, plus `confidence_score`, `assumptions`, and `limitations`.
- **Missingness & scenarios**: EPW sentinels become `None` + explicit `missing_flags`; morphed weather is tagged `scenario_not_forecast`.
- **Conditioned vs. free-running**: Free-running spaces report adaptive comfort & overheat hours—never synthetic cooling energy without cooling equipment.

## Local Setup (`.venv`, No Docker)
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e "backend[dev]"
```
Set `DATABASE_URL` / `REDIS_URL` in `.env` (see `.env.example`) when using Postgres/Redis. Local `RunStore` defaults to SQLite (`data/tensorstruct_runs.db`) in WAL mode with `busy_timeout=5000ms` and `BEFORE UPDATE/DELETE` immutability triggers; Alembic (`backend/alembic/`) manages Postgres/PostGIS migrations.

## Progress (Through Phase 3)
- **Phase 1**: Foundation, v2 schemas/units, BDT catalog, DB models + Alembic.
- **Phase 2**: Climate & site (`engines/climate/`, `engines/site/` — EPW/SHA256 cache, `pvlib` solar/shading, scenario morphing, ventilation flags).
- **Phase 3**: Building model & geometry (`engines/geometry/` — confirmation gate, closed-polygon/opening validators, WWR, symmetric thermal adjacency graph, exposure classification).
- **Gate G1 Status (`partial`)**: Synthetic BESTEST-style suite (`data/benchmarks/bestest_suite.v1.json`) passes; independent EnergyPlus reference outputs are not yet present.

## Running Tests
```powershell
.\.venv\Scripts\pytest.exe -q --tb=short
```

## Model, Data & Operational Limitations
- **Cost & Material Catalog**: `data/material_catalog.v1.json` uses regional baseline/survey BDT ranges (`min_bdt`/`likely_bdt`/`max_bdt`) that require local contractor verification before procurement.
- **Weather & Sensor Data**: EPW cache records `source`, `period`, `weather_sha256`, and `license`; `dhaka_apartment_sensor_log.csv` is a demo log (`is_real_logger_data: false`), not live field telemetry.
- **Floor-Plan Parsing**: `engines/floorplan_cv/` parses occupancy grids (`occupancy_grid_geometry_parser`); no raw raster image-to-grid CV model is bundled.
- **Job Queue & Dependencies**: `LocalJobQueue` is an in-process non-durable `ThreadPoolExecutor` (in-flight jobs are lost on restart; use Redis/Celery for multi-user durability). `backend/pyproject.toml` specifies `>=` bounds; pin with `pip freeze` for release builds.
