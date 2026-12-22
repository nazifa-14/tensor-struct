# CoolBuild proposal → implementation changes

Source: `CoolBuild_Project_Proposal (1).docx`. This file maps each proposal feature to what is now built, and lists every change made in this pass. Status: **done**, **partial** (with reason) or **not done**.

## Proposal feature coverage

| Proposal module / goal | Status | Where |
|---|---|---|
| 5.1 Building input and digital model (form + floor plan, normalized model) | **done** | `/analyze`: upload + tracing, sample, and a new **"Enter dimensions"** form (no drawing needed) that generates an editable plan; `backend/engine/geometry.py` normalizes and confirms |
| Floor-plan assistance with user confirmation (8.1) | **done (assisted)** | New `src/lib/autotrace.ts`: suggests the outer wall rectangle from the uploaded image with a confidence score; the user edits and must confirm. Not a learned model. |
| 5.2 Climate: temperature, humidity, solar, wind; missing data identified | **done (synthetic data)** | `weather.py` adds humidity and wind, `summary()` with missing-hours count; `/api/v1/climate`; climate preview in the analyze context step and a climate card in findings. Data is still synthetic (no licensed EPW). |
| Multiple weather scenarios / climate resilience (roadmap) | **done** | New `heatwave_stress_test` scenario (+3.5 °C week), selectable per run; demo includes a heatwave run |
| 5.3 Heat and comfort diagnosis with evidence | **done** | Per-surface heat balance, ranked problem surfaces (single zone: no room ranking) |
| 5.4 Intervention library with applicability, cost, effects, maintenance, limitations | **done** | `catalog.json` 0.3.0: added **wall insulation, window film, shade trees, cross-ventilation**; every item has applicability, maintenance, limitations and exclusions; catalog page shows them |
| Context-sensitive advice (humidity, air quality, security, noise) | **done** | `run.caveats()`: rules from the run's climate (humid nights) and building (floors), shown in findings and reports |
| 5.5 Simulation records assumptions and input quality | **done** | New `input_quality` (high/medium/low, provided vs defaulted, what to measure first) and `LOW_INPUT_QUALITY` flag |
| 5.6 Budget-aware optimization with priorities | **done** | Engine takes `budget_bdt` and `priority` (balanced / comfort / cost); exhaustive search over feasible packages (exclusions respected); `recommendation` with rationale lines each tied to a report field. G3 checks budget compliance. NSGA-II not needed: the full set is enumerated exactly. |
| 5.7 Before/after visualization, toggles, labelled simulated | **done** | Existing split view + toggles; toggles now disable incompatible options; heat overlay labelled simulated; new interventions visible in 3D (render, film tint, vents, shade trees) |
| 5.8 AI assistant (tool-using, cites outputs) and report generator | **done** | `backend/engine/assistant.py`: tools over the stored run, claims with field paths, validator that rejects any number no tool returned. Optional Gemini engine (set `GEMINI_API_KEY`; model `gemini-3.8-flash`, override with `GEMINI_MODEL`) uses function calling over the same tools and falls back to the grounded answer if validation fails, the answer is blocked, or the API errors. On the deployed demo site, `frontend/src/app/api/assistant/route.ts` lets Gemini phrase answers from the run's precomputed grounded answers, with the same number check. Findings has an assistant panel; reports include an **action plan**. Gate **G4 now passes** (fixtures + adversarial prompts). |
| Building archetypes (house, apartment, classroom, office) | **done** | `building_type` sets default internal gains |
| Background jobs for long runs | **done (in-process)** | `POST /api/v1/jobs`, `GET /api/v1/jobs/{id}` with real stage/progress; analyze page shows live progress. Not Redis/Celery yet. |
| Measured validation against EnergyPlus (G1) | **not done** | Needs EnergyPlus runs; G1 stays pending |
| PostgreSQL/PostGIS, auth, object storage, Docker | **not done** | Out of scope (file store remains; earlier brief said no Docker) |
| Sensor calibration, multi-zone, neighbourhood scale | **not done** | Roadmap items |
| Product name | unchanged | Still "tensor-struct"; rename to CoolBuild if you want |

## Navigation and seamlessness

- New navbar: primary links with icons and animated underline, **Learn** dropdown (Validation, Methodology, Catalog, About) with descriptions, live **G1–G4 gate squares**, Demo/Live pill, **New analysis** CTA, scroll-progress hairline, compact glass bar on scroll, grouped mobile drawer.
- **Command palette** (Ctrl+K / ⌘K): pages, every stored run, its report and its assistant.
- `/analyze?sample=1` loads the sample in one click (landing hero "Try the sample building", palette).
- **Draft autosave/resume** for analyses (local to the browser; uploaded images are not stored, only their tracing).
- Live mode sends only inputs the user changed, so input quality is honest.

## Backend/API changes

- `report/3`, `viz/3` (humidity and wind series; hourly detail stored for baseline, single interventions and Pareto packages to keep files small).
- New endpoints: `/api/v1/jobs`, `/api/v1/jobs/{id}`, `/api/v1/runs/{id}/assistant` (GET suggested, POST ask), `/api/v1/climate`.
- Engine versions bumped (weather 0.2.0, thermal 0.3.0, optimizer 0.3.0); no LLM SDK dependency: the Gemini engine calls the REST API through `httpx`.
- Demo data re-exported: 5 runs, assistant answers and climate files.

## Tests

- Python: **61 passed** (new: exclusions, budget and priority, building type, heatwave, input quality, caveats, progress, assistant intents, validator, Claude path with a fake client including refusal and ungrounded-answer fallback, jobs, assistant and climate APIs). G1 pending, G2–G4 passed.
- Frontend unit: **17 passed** (new: outline suggestion, dimensions plan WWR, contract test validating every demo file against the Zod schemas).
- Playwright e2e: **14 passed** (analyze: sample, upload with outline suggestion, dimensions path, one-click sample; app: landing, findings toggles, report export, no cooling energy for free-running, overflow at 390/820/1440, axe, assistant, navbar and command palette).

## Fixes found while testing

- Zod contract rejected `budget_bdt: null` → fixed and guarded by the new contract test.
- Effects returning a value (`scrollIntoView`) crashed React on the assistant panel and report navigation → fixed.
- Scrollable tables were not keyboard-focusable (axe) → fixed.
- Outline suggestion traced the outer edge of thick wall lines and rounded opposite walls in opposite directions → now uses the exact line centre.
- Command palette fetched runs only when opened, so fast typing found nothing → runs are prefetched.

## Left to do

- Try the Gemini assistant with a real key (`GEMINI_API_KEY` on the backend, or as a Vercel environment variable for the demo site). It is tested only with a fake client.
- G1 (EnergyPlus validation), the database/auth/storage stack and the roadmap items listed above.
