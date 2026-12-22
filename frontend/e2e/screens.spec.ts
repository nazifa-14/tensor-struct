// Screenshot sweep. Run with SCREENS=<folder name>, e.g. SCREENS=phase1 npx playwright test screens
import { test, type Page } from "@playwright/test";
import { readFileSync } from "node:fs";
import path from "node:path";

const DIR = process.env.SCREENS;
const OUT = path.resolve(process.cwd(), "..", "docs", "ui", "screens", DIR ?? "adhoc");
const WIDTHS = [
  ["desktop", 1440, 900],
  ["tablet", 820, 1180],
  ["phone", 390, 844],
] as const;

const runs = JSON.parse(readFileSync(path.join(process.cwd(), "public", "demo-data", "runs.json"), "utf8"));
const runId: string = runs[0].run_id;
const ROUTES = [
  ["landing", "/"],
  ["analyze", "/analyze"],
  ["runs", "/runs"],
  ["run", `/runs/${runId}`],
  ["viewer", "/viewer"],
  ["compare", "/compare"],
  ["report", `/reports/${runId}`],
  ["validation", "/validation"],
  ["methodology", "/methodology"],
  ["catalog", "/catalog"],
  ["about", "/about"],
  ["design", "/design"],
];

async function settle(page: Page) {
  await page.waitForLoadState("load");
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(3000); // let data fetches and the 3D scene settle
}

test.skip(!DIR, "set SCREENS to capture screenshots");

for (const [name, route] of ROUTES) {
  test(`screens ${name}`, async ({ browser }) => {
    for (const [label, width, height] of WIDTHS) {
      const page = await browser.newPage({ viewport: { width, height } });
      const res = await page.goto(route);
      if (res?.status() === 404) {
        await page.close();
        test.skip(true, `${route} not built yet`);
        return;
      }
      await settle(page);
      await page.screenshot({ path: path.join(OUT, `${name}-${label}.png`), fullPage: label !== "desktop" || name !== "viewer" });
      await page.close();
    }
  });
}
