# tensor-struct — Starter Specification

## Overview
`tensor-struct` is a climate-adaptive building intelligence platform for physics-based thermal simulation and budget-aware passive-cooling optimization, tailored to South Asian / Bangladesh urban and peri-urban building stock.

## Supported Archetypes (Phase 1)
- `apartment`
- `classroom`
- `office`
- `commercial`

## Units & Uncertainty Policy
1. **Explicit Units**: All physical, geometric, thermal, and financial fields carry explicit unit suffixes:
   - Area: `_m2`
   - Thermal transmittance (U-value): `_w_m2k`
   - Currency (Bangladeshi Taka): `_bdt`
   - Angles / coordinates: `_deg`
   - Ratios / percentages: `_pct`
   - Temperature: `_c`
2. **Uncertainty Metadata**: Core domain schemas and DB records carry `confidence_score` (`0.0–1.0`), optional `uncertainty_pct`, `assumptions`, and `data_source`.

## Architecture (Phased)
- **Phase 1 (Current)**: Repo scaffold, Docker Compose (PostGIS + Redis), Pydantic v2 domain schemas + unit helpers, versioned BDT material & passive-cooling catalog (`data/material_catalog.v1.json`), SQLAlchemy/GeoAlchemy2 models + Alembic setup, and unit tests.
- **Phase 2+ (Planned)**: Physics-based RC / EnergyPlus-surrogate thermal simulation in `engines/`, budget-constrained passive-cooling optimizer, API endpoints, and interactive Next.js frontend.
