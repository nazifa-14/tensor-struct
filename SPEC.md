# tensor-struct — Specification (v2)

## Overview
`tensor-struct` is a climate-adaptive building intelligence platform for physics-based thermal simulation and budget-aware passive-cooling optimization for South Asian / Bangladesh building stock.

## Supported Archetypes
- `apartment`, `classroom`, `office`, `commercial`

## Units, Cost Ranges & Provenance Conventions
1. **Explicit Unit Suffixes**:
   - Area: `_m2`
   - U-value: `_w_m2k`
   - Angles / coordinates: `_deg`
   - Absolute temperature: `_degc`
   - Temperature deltas / degree-days: `_k_delta`
   - Percentages (`0.0–100.0`): `_pct`
   - Unitless ratios (`0.0–1.0`): `_frac` (e.g., `albedo_frac`, `solar_reflectance_frac`)
   - Currency (BDT): `_bdt`
2. **Cost Ranges (`CostRangeBDT`)**:
   - `min_bdt <= likely_bdt <= max_bdt` (all `>= 0`) with provenance (`source`, `updated_date`, `region`, `price_basis`).
3. **Uncertainty Metadata (`UncertaintyMetadata`)**:
   - `confidence_score` (`0.0–1.0`), optional `uncertainty_pct` (`0.0–100.0`), `assumptions`, `data_source`.
   - Material catalog (`data/material_catalog.v1.json`) tracks `version`, `currency`, `updated_date`, `source`, and `confidence_score`.

## Architecture & Engine Boundary
- `engines/` MUST remain pure physics/optimization logic with zero imports from `backend/`, `frontend/`, web, or DB layers.
- **Model Roles**:
  - **RC Thermal Network (Production)**: Fast, deterministic hourly/sub-hourly RC solver used for production simulation and final candidate evaluation.
  - **EnergyPlus (Reference)**: High-fidelity offline benchmark used to calibrate and validate RC archetype parameters.
  - **Surrogate (Pre-filter + Physics Re-check)**: Learned/regression surrogate used only to prune large intervention search spaces; top candidates MUST be re-evaluated by the RC production engine before returning results.

## v2 Phases & Validation Gates
- **Phase 1 — Foundation & Contracts (Complete)**: Repo scaffold, Pydantic v2 schemas, unit helpers, versioned BDT catalog, SQLAlchemy/GeoAlchemy2 models + Alembic, and unit tests.
  - *Gate*: `pytest -q` passes; `engines/` has zero `backend/`/`frontend/`/DB imports; all v2 unit/cost/provenance conventions enforced.
- **Phase 2 — Climate & Site (Complete)**:
  - Pure `engines/climate/` (EPW parser with explicit missing-data flags + `WeatherProvenance` SHA256, `WeatherCache` local filesystem cache, `pvlib` solar position & POA irradiance, delta scenario morphing tagged `scenario_not_forecast`) and `engines/site/` (obstruction/overhang shading exposure, microclimate/ventilation flags for temp/humidity/AQI/noise).
  - Thin `backend/services/climate_service.py` + Phase 2 Pydantic schemas.
  - *Gate*: Dhaka sample tests pass for EPW missingness, SHA256 cache, `pvlib` solar/shading, scenario tagging, and ventilation flags; `engines/` import boundary test passes.
- **Phase 3 — Building Model & Geometry (Complete)**:
  - Pure `engines/geometry/` contracts (`GeometryProposal` vs. `ConfirmedBuildingGeometry` confirmation gate), closed-polygon & opening validators, zone/building area/volume/WWR (`_frac` and `_pct`), symmetric thermal adjacency graph (`shared_wall`, `shared_floor_ceiling`), and wall/roof/opening exposure classification (`exposed_exterior`, `shaded_exterior`, `adiabatic_interior`) integrated with `engines/site/`.
  - Thin `backend/services/geometry_service.py` + Phase 3 schemas (`confidence_score`, `assumptions`, `limitations`).
  - *Gate*: Property/unit tests pass for closed polygons, area/volume consistency, adjacency symmetry, WWR, confirmation gate, and `engines/` boundary.
- **Phase 4 — RC Physics Engine & Calibration (In Progress — Core Implemented)**:
  - Pure `engines/thermal_rc/` (deterministic implicit 1R1C thermal + moisture balance solver, `humidity_ratio_from_rh`, ASHRAE 140 / EnergyPlus reference comparison hook) and `engines/comfort/` (ASHRAE 55 adaptive comfort + setpoint unmet hours).
  - Enforces free-running vs. conditioned honesty (`total_cooling_kwh=None` without cooling equipment).
  - Thin `backend/schemas/thermal.py` + `backend/services/thermal_service.py`.
  - *Gate*: Free-running/conditioned, moisture, comfort, and ASHRAE 140 hook tests pass; full EnergyPlus multi-archetype calibration pending.
- **Phase 5 — Interventions & Scenarios (Complete)**:
  - Pure `engines/interventions/` (`catalog_adapter.py` applicability checks + physical parameter deltas + `CostBandBDT`, `scenarios.py` deterministic morphed climate + bundle evaluation tagged `scenario_not_forecast`).
  - Thin `backend/schemas/intervention.py` + `backend/services/intervention_service.py` bridging `data/material_catalog.v1.json` to RC scenarios.
  - *Gate*: Applicability, cost-band scaling, scenario tagging, and free-running honesty tests pass; `engines/` boundary preserved.
- **Phase 6 — Budget-Aware Optimizer (Complete)**:
  - Pure `engines/optimization/` (`constraints.py` hard/soft budget & comfort constraints, `enumerate.py` exact portfolio enumeration, `multiobjective.py` Pareto frontier + deterministic NSGA-II + `worst_case`/`regret_spread` robust evaluation without fabricated probabilities).
  - Thin `backend/schemas/optimization.py` + `backend/services/optimization_service.py` bridging `data/material_catalog.v1.json` to RC-verified Pareto & robust portfolios.
  - *Gate G2*: Exact enumeration vs. NSGA-II parity on small spaces, hard/soft constraint filtering (infeasible candidates never hidden), `CostRangeBDT` bounds preserved, scenario tags (`scenario_not_forecast`) enforced, and `engines/` boundary clean.
- **Phase 7 — Uncertainty & Sensitivity (Complete)**:
  - Pure `engines/uncertainty/` (deterministic-seeded Monte Carlo quantile/spread evaluation over explicit triangular/uniform parameter & cost bounds) and `engines/sensitivity/` (Morris elementary-effects screening on `peak_indoor_degc`).
  - Thin `backend/schemas/uncertainty.py` + `backend/services/uncertainty_service.py` surfacing distribution assumptions, limitations, and `scenario_not_forecast` tags.
  - *Gate*: Seeded reproducibility, quantile ordering, Morris rank ordering, free-running `cooling_kwh=None` honesty, and `engines/` boundary tests pass.
- **Phase 8 — Calibration (Complete)**:
  - Pure `engines/calibration/` (`sensors.py` CSV validation with explicit gap/missingness flags and zero silent interpolation, `bayesian.py` deterministic grid-Bayesian 3-parameter RC calibration, `evaluation.py` strict held-out out-of-sample `rmse_degc`/`mae_degc`/`bias_k_delta`/`coverage_80_frac`).
  - Thin `backend/schemas/calibration.py` + `backend/services/calibration_service.py`.
  - *Gate*: CSV validation/missingness, Bayesian convergence, held-out out-of-sample skill improvement, and `engines/` boundary tests pass.
- **Phase 9 — Surrogates & Gate G3 (Complete)**:
  - Pure `engines/surrogates/` (`model.py` deterministic ridge surrogate trained on RC samples with `[p10, pred, p90]` intervals and `TrainingDomainBounds`, `gate.py` mandatory Gate G3 physics re-check on `OUT_OF_DOMAIN`, `HIGH_UNCERTAINTY`, `TOP_CANDIDATE_RECHECK`, or `FORCED_AUDIT`).
  - Thin `backend/schemas/surrogate.py` + `backend/services/surrogate_service.py`.
  - *Gate G3*: Surrogate outputs never bypass physics for top candidates or out-of-domain inputs; uncertainty intervals, fallback flags, `scenario_not_forecast` tags, and `engines/` boundary verified.
- **Phase 10 — Floor-Plan CV (Complete)**:
  - Pure `engines/floorplan_cv/` (`extractor.py` deterministic occupancy-grid room/opening extraction with explicit `MISSING_OR_INVALID_SCALE`, `NON_RECTANGULAR_ROOM_APPROXIMATION`, and `LOW_CONFIDENCE_TINY_ROOM` ambiguity flags; `draft_builder.py` converts extractions into unconfirmed `GeometryProposal` drafts requiring explicit human confirmation/scale overrides).
  - Thin `backend/schemas/floorplan.py` + `backend/services/floorplan_service.py`.
  - *Gate*: Missing-scale refusal, ambiguity flagging, unconfirmed vs. confirmed geometry gate, adjacency/WWR integration, and `engines/` boundary tests pass.
- **Phase 11 — G1 Benchmarks, Multi-Node RC, Run Store & CI (Complete — Gate G1 `partial`)**:
  - `engines/thermal_rc/multinode.py` (2R2C air + heavy RCC envelope mass solver) + `data/benchmarks/bestest_suite.v1.json` (synthetic BESTEST-style fixtures with held-out `BESTEST-HELD-OUT-900-CTRL`; `is_independent_energyplus: false`, so Gate G1 remains `partial` until real EnergyPlus reference outputs exist) + `scripts/run_golden_benchmarks.py`.
  - Immutable `RunStore` (`input_sha256`, `output_sha256`, `catalog_version`, `engine_versions`, ORM `before_update` guard, `rerun_and_compare`) + `LocalJobQueue` + FastAPI `/api/v1/runs`, `/api/v1/runs/{run_id}/report`, `/api/v1/gates`.
  - `.github/workflows/ci.yml` running `pytest -q --tb=short` + Gate G1 benchmarks.
- **Phase 12 — Review Gap Hardening & Task Agent (Complete)**:
  - Guideline 14 `cvrmse_pct`/`nmbe_pct` in held-out calibration; `compute_wind_stack_ach` + occupant `window_open_frac_bounds`; `percentile` (`P90`) robust optimization mode; ASHRAE 55 `> 33.5 °C` setpoint fallback; `parse_occupancy_grid_geometry` + `held_out_floorplans.v1.json`; explicit latent-load limitation.
  - `backend/agent/` (`AgentToolRegistry`, `AgentSession` allow-list & step/time budgets, `StructuredClaim`, `verify_structured_claims`, `detect_ungrounded_prose_numbers` — Gate G4).
- **Phase 13 — Frontend, Gate Dashboard & Hardening (Complete)**:
  - `frontend/` creamy beige theme (`#F7F3EB`), cement-droplet motif, `/api/v1/runs` + `/api/v1/gates` (`G1`–`G4` status), `GeometryEditor`, JSON/HTML engineering report export, illustrative-badged `BuildingDemo3D`, and bounded property/fuzz tests.
  - Operational & provenance notes: `LocalJobQueue` is non-durable in-process; API enforces upload size/type checks (`1 MB`, `.epw`/`.csv`/`.json`), rate limiting, and configurable CORS; demo sensor/floor-plan/catalog limitations documented explicitly.

## Open ADRs
- **ADR-001 (RC Calibration Tolerance)**: Define acceptable RMSE / peak-temp `_k_delta` error bounds between RC production solver and EnergyPlus reference runs per archetype.
- **ADR-002 (Budget Constraint Basis)**: Decide whether hard optimization budget caps apply to `likely_bdt` (with `max_bdt` warning) or strictly `max_bdt`.
- **ADR-003 (Surrogate Fallback & Confidence)**: Define confidence-score penalty and fallback rules when surrogate predictions diverge from RC physics re-check.
- **ADR-004 (Regional Cost Indexing)**: Formalize fallback hierarchy when a material lacks a city-specific `regional_cost_per_m2` entry (use `national_baseline` vs. regional multiplier).
