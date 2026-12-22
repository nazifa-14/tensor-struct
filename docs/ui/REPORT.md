# UI redesign: final report

Branch `feat/ui-redesign`, one commit per phase. Screenshots per phase in `docs/ui/screens/phaseN/` (desktop 1440, tablet 820, phone 390); before/after of the 3D in `docs/ui/screens/before-after-3d.png`.

## What changed per phase

| Phase | Commit | Changes |
|---|---|---|
| 0 | `e444813` | Baseline of the existing M1 code. |
| 1 Audit and design system | `9ecce53` | `AUDIT.md`; tokens in `globals.css` (static theme) and `lib/tokens.ts`; component library (Button, Card, Tabs, Stepper, Tooltip, Badge incl. status and Illustrative, Table, Drawer, Dialog, Skeleton, EmptyState, ErrorState, DimensionLine, SectionDivider, MetricTile, StatusChip); `/design`; marketing layout and app shell with sidebar; sticky compacting nav with mobile drawer and skip link; footer with positioning statement and data commit; `/login` stub behind a flag. |
| 2 Data layer | `53893b3` | Engine: per-surface heat flows (exact energy balance, new G2 check), one-at-a-time sensitivity, min/likely/max costs, traced-plan geometry with a confirm hash that `run` requires. API: confirm-geometry, uploads/validate (byte sniffing), report alias. Contracts `report/2` and `viz/2` (geometry, facades with exposure classes, focus-window hourly series for every package, daily stats, sun, intervention-to-visual map, engine versions, scenario tag) validated with Zod. Export adds a procedural sample plan and its run; a staleness test fails when engines change without re-export. |
| 3 3D engine | `14208f5` | `buildingToMeshSpec` rewritten: walls with real openings, framed recessed glazing (area tested equal to engine WWR), projecting slabs, roof with parapet, plinth, stair core and plant box, fins, vents, roof insulation, zone volumes. Merged geometry per material (a handful of draw calls); lightformer environment (no network HDR), sun light and path from stored positions, contact shadows, fading grid, N8AO + SMAA, camera presets, solid-to-X-ray clipping planes, section cut, hover facade callouts, room picking, airflow from stored ACH, scale cues, PNG export, WebGL fallback, reduced motion. Old massing component removed. |
| 4 Findings and viewer | `6e9cd09` | `/runs/[id]` 60/40 split with pinned viewer (heat overlay, time slider, intervention toggles, before/after) and findings (flags, summary, ranked problem surfaces, heat-gain breakdown, budget-aware recommendations, Pareto with hover/filter/budget overlay, sensitivity, hourly chart, assumptions, provenance, JSON export). `/viewer`, `/compare` (shared camera, ▲▼ differences), `/reports`, printable `/reports/[id]`. |
| 5 Upload to findings | `d1d413a` | `/analyze`: upload with content checks or sample building, scale from two points and north, tracing (outline, rooms, windows, doors, snap, undo/redo, vertex drag, delete, zoom) with live 3D extrusion, confirm gate that blocks running, context with defaults and uncertain inputs flagged, review with staged run; demo mode replays the stored sample run and labels it exact or substitute. Importer extension point. |
| 6 Landing and content | `8a03b79` | Hero assembles the stored building from construction lines and dissolves it to X-ray on scroll (static toggle and no pinning with reduced motion, line-drawn poster until the canvas mounts); story sections read the stored sample run. Validation with per-gate meaning and evidence tables, catalog, about with verified licenses, methodology with equations, runs list with filters. |
| 7 Quality | this commit | E2E tests (landing, canvas mount, toggles change the scene, report export, free-running shows no cooling energy, trace flow for sample and upload), overflow checks at 390/820/1440 on every page, axe scan with no serious or critical issues; contrast fix for the amber status colour; overflow fixes; scale cues badged Illustrative; README frontend section; CI runs the e2e suite. |

## Test results (final run)

- Python: **41 passed** (engine, geometry, gates, API, demo-data freshness). Started at 21.
- Frontend unit (`npm test`): **13 passed** (mesh generator incl. window area = WWR and wall + glass = facade, geometry mirror agreeing with Python, tracing helpers).
- Playwright e2e (`npm run e2e`): **10 passed**, including axe (WCAG 2 A/AA, serious and critical: none) and no horizontal overflow on 13 routes at 390, 820 and 1440 px.
- `npm run lint`: 0 problems. `tsc --noEmit`: clean. `next build`: passes; shared first-load JS 103 kB, largest route `/analyze` 143 kB; three.js loads only with a 3D view.

## Known gaps

- **Not deployed.** Vercel needs your account (A7/A8).
- **Lighthouse not run.** No Lighthouse in the toolchain; bundle sizes above are from `next build`. Visual regression is screenshot sweeps only, not pixel diffs.
- **Live mode not exercised in a browser against a running API.** The API paths are covered by pytest; the frontend live branch is typed and Zod-validated but untested end to end.
- **PDF plans** pass validation but cannot be shown as an underlay.
- **Per-room results** are not possible with the single-zone engine; rooms are labels and pickable shapes only.
- **Morris/Sobol sensitivity, G4 assistant, real weather, real costs**: still open (D2, D4, D6, D8).
- Post-processing is off on touch devices and in the transparent hero; screenshots use software WebGL, so they look softer than a GPU render.
- No usability sessions were held.

## Honesty-rule trade-offs

- **Rooms → surfaces.** "Ranked problem rooms" became ranked envelope surfaces, because a single-zone model cannot rank rooms.
- **Equivalent rectangle.** Traced plans are simulated as an equivalent rectangle; the run carries a flag and the confirm step shows the area ratio.
- **Demo replay.** Without a backend the analyze flow replays the stored sample run, labelled exact only when inputs match, otherwise "your building was not simulated".
- **Likely cost** is the midpoint of placeholder ranges, labelled wherever shown.
- **Sensitivity** is one-at-a-time, labelled "not Morris".
- **Massing extras** (core, plant box, parapet, plinth, slab edges) are schematic and do not change the simulated envelope; trees and the figure carry an Illustrative badge.
- **G1** is shown as `pending` (the data), not `partial` (the brief).
