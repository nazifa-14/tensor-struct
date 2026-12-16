# Assumptions made during the UI redesign

Each item notes where the brief and the repository disagreed, and what was done.

1. **Engine location.** The brief names `engines/`; this repo keeps the pure-Python engines in `backend/engine/`. They already import nothing from `backend/app` or the frontend, so they were not moved (moving them would only churn history).
2. **Gate G1 status.** The brief says G1 is `partial`; the stored evidence says `pending` (no EnergyPlus results are committed). The UI shows what the data says, and treats both `partial` and `pending` as "not yet independently validated".
3. **Test count.** The brief expects "88+ existing tests". This codebase started with 24 (21 Python, 3 Node). All existing tests are kept and extended.
4. **Accent colour.** Terracotta `#A6461F` (contrast about 5.4:1 on the beige base). Deep steel blue is kept as a secondary data/info colour only.
5. **GitHub link.** No repository URL is known, so the nav shows a GitHub link only when `NEXT_PUBLIC_GITHUB_URL` is set.
6. **Sign in.** Only a stub `/login` page and nav item, both hidden unless `NEXT_PUBLIC_AUTH_ENABLED=true`. No auth logic.
7. **Reports index.** The brief lists `/reports/[id]` but the nav has "Reports"; a small `/reports` index lists the runs with links to their reports.
