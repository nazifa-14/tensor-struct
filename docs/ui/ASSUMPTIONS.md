# Assumptions made during the UI redesign

Each item notes where the brief and the repository disagreed, and what was done.

1. **Engine location.** The brief names `engines/`; this repo keeps the pure-Python engines in `backend/engine/`. They already import nothing from `backend/app` or the frontend, so they were not moved (moving them would only churn history).
2. **Gate G1 status.** The brief says G1 is `partial`; the stored evidence says `pending` (no EnergyPlus results are committed). The UI shows what the data says, and treats both `partial` and `pending` as "not yet independently validated".
3. **Test count.** The brief expects "88+ existing tests". This codebase started with 24 (21 Python, 3 Node). All existing tests are kept and extended.
4. **Accent colour.** Terracotta `#A6461F` (contrast about 5.4:1 on the beige base). Deep steel blue is kept as a secondary data/info colour only.
5. **GitHub link.** No repository URL is known, so the nav shows a GitHub link only when `NEXT_PUBLIC_GITHUB_URL` is set.
6. **Sign in.** Only a stub `/login` page and nav item, both hidden unless `NEXT_PUBLIC_AUTH_ENABLED=true`. No auth logic.
7. **Reports index.** The brief lists `/reports/[id]` but the nav has "Reports"; a small `/reports` index lists the runs with links to their reports.
8. **Traced plans run as an equivalent rectangle.** The engine is a single-zone rectangle model. A traced outline is converted to a rectangle with the same facade length per orientation and the traced window-to-wall ratios; the run carries the flag `TRACED_PLAN_MODELLED_AS_EQUIVALENT_RECTANGLE`, and the confirm step shows the area difference. The 3D view keeps the traced shape, labelled "Schematic massing from your inputs".
9. **Problem rooms → problem surfaces.** A single-zone model cannot rank rooms honestly. The findings rank envelope surfaces (roof, walls and windows per facade, ventilation, internal gains) by their net heat into the zone during problem hours, from a new engine heat balance that closes the energy balance exactly (checked in G2).
10. **Sensitivity is one-at-a-time, not Morris.** Each uncertain input moves alone between its bounds on the baseline; labelled as such.
11. **Likely cost = midpoint** of the placeholder range, labelled in every report.
12. **PDF plans.** PDFs pass upload validation, but this version cannot render them as a tracing underlay (no PDF renderer is bundled). The user is asked to export the page as an image.
13. **Demo-mode runs.** Without a backend no new simulation can run. The last step replays the stored sample run: marked "exact" only when the confirmed proposal and context equal the stored sample's inputs, otherwise clearly marked as a substitute.
14. **Windows repeat on every floor.** Traced windows apply to all floors; per-floor glazing is not supported yet.
15. **Massing extras are schematic.** The stair core above the roof, plant box, plinth, parapet and projecting slabs are added for legibility and do not change the simulated envelope.
16. **Airflow arrows show magnitude only.** The engine does not model wind direction, so arrows are double-headed and labelled "direction not modelled".
