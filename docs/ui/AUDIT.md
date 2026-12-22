# Frontend audit (before the redesign)

Snapshot of commit `e444813`. Screenshots: `docs/ui/screens/before/`.

## What exists

**Repository shape** (differs from the redesign brief; see `ASSUMPTIONS.md`):

- Engines live in `backend/engine/` (pure Python, no imports from `backend/app` or the frontend): `weather`, `thermal` (single-zone 1R1C), `comfort` (ASHRAE 55 adaptive), `optimize` (exhaustive enumeration + Pareto), `uncertainty` (Monte Carlo), `run` (orchestration, hashing, exports), `gates` (G1–G4 from evidence).
- API `backend/app/main.py`: `/healthz`, `/health`, `GET/POST /api/v1/runs`, `/api/v1/runs/{id}`, `/api/v1/runs/{id}/viz`, `/api/v1/gates`, `/api/v1/catalog`. No `confirm-geometry`, `uploads/validate` or `report` endpoints yet.
- Tests: 21 Python tests (engine, gates, API) and 3 Node tests (mesh spec). There is no `SPEC.md`; the "88 tests" in the brief refer to a codebase that does not exist here.

**Pages** (`frontend/src/app/`): `/` landing, `/runs`, `/runs/[id]`, `/validation`, `/methodology`, 404.

**Components**: `Nav`, `Footer`, `GatePanel`, `ParetoChart` (SVG), `SeriesChart` (SVG), `Massing` + `MassingView` (R3F), `ui.tsx` (Badge, StatusBadge, Tile, Section, TrussDivider, Loading, ErrorState, Mono). No GeometryEditor, no BuildingDemo3D.

**Data contracts** (`frontend/src/lib/api.ts`, Zod):

| Payload | Source (demo / live) | Notes |
|---|---|---|
| runs list | `/demo-data/runs.json` / `GET /api/v1/runs` | summary rows |
| `report/1` | `/demo-data/runs/{id}.json` / `GET /api/v1/runs/{id}` | packages, flags, assumptions, limitations, hashes, catalog |
| `viz/1` | `/demo-data/viz/{id}.json` / `GET /api/v1/runs/{id}/viz` | rectangle geometry, hourly temps for Pareto packages only, sun |
| gates | `/demo-data/gates.json` / `GET /api/v1/gates` | G1 pending, G2 passed, G3 passed, G4 pending; commit-stamped |
| catalog | `/demo-data/catalog.json` / `GET /api/v1/catalog` | placeholder cost ranges |

## What looks wrong

1. **3D reads as a toy.** One box with windows painted on, a saturated red facade, no slab edges, no outlines, flat default lighting, no ground contact. The heat colour is applied to the whole exterior, so the building looks red-hot rather than architectural.
2. **No product flow.** No way to bring your own building: no upload, tracing or confirm step. The site is a viewer of three canned runs.
3. **One layout for everything.** Marketing pages and data screens share the same container, so the results page is a long scroll instead of a working screen.
4. **Navigation is thin.** Three links. Compare, viewer, reports, catalog and about don't exist.
5. **Uneven composition.** On the landing page the Pareto preview leaves an empty half column, and the hero model panel floats against the grid. Chamfers, hatch and blueprint grids appear on many surfaces, so none of them reads as special.
6. **Findings are thin.** There's no heat-gain breakdown, no problem ranking, no sensitivity, and costs are min/max only.
7. **Hourly series stop at the Pareto front.** Other packages can't be shown in 3D.
8. **No component library or token reference.** Spacing and type sizes are picked ad hoc per page.
9. **Footer shows `uncommitted`.** Demo data was exported before the first commit.
