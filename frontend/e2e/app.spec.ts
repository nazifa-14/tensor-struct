import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import { readFileSync } from "node:fs";
import path from "node:path";

const runs = JSON.parse(readFileSync(path.join(process.cwd(), "public", "demo-data", "runs.json"), "utf8"));
const RUN = runs.find((r: { geometry_kind: string }) => r.geometry_kind === "rectangle").run_id as string;
const PAGES = ["/", "/analyze", "/runs", `/runs/${RUN}`, "/viewer", "/compare", "/reports", `/reports/${RUN}`, "/validation", "/methodology", "/catalog", "/about", "/design"];

test("landing loads with hero, gates and limitations", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("retrofit");
  await expect(page.locator("canvas").first()).toBeVisible({ timeout: 20_000 });
  await expect(page.getByText("Honest gates, traceable numbers")).toBeVisible();
  await expect(page.getByText("Decision support, not certified engineering advice").first()).toBeVisible();
  expect(errors).toEqual([]);
});

test("findings: canvas mounts and intervention toggles change the scene", async ({ page }) => {
  await page.goto(`/runs/${RUN}`);
  await expect(page.locator("canvas").first()).toBeVisible({ timeout: 20_000 });
  const caption = page.locator("figcaption").first();
  const before = await caption.textContent();
  const toggle = page.getByRole("checkbox", { name: "External shading fins and overhangs" });
  const wasChecked = await toggle.isChecked();
  await toggle.click();
  await expect(toggle).toBeChecked({ checked: !wasChecked });
  await expect(caption).not.toHaveText(before ?? "");
  await expect(page.getByText("Problem surfaces")).toBeVisible();
  await page.getByRole("tab", { name: "Before / after" }).click();
  await expect(caption).toContainText(" vs ");
});

test("report exports JSON and has a printable page", async ({ page }) => {
  await page.goto(`/runs/${RUN}`);
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download JSON" }).click();
  const file = await download;
  expect(file.suggestedFilename()).toBe(`tensor-struct-run-${RUN}.json`);
  const json = JSON.parse(readFileSync(await file.path(), "utf8"));
  expect(json.run_id).toBe(RUN);
  await page.getByRole("link", { name: "Printable report" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expect(page.getByRole("button", { name: "Print / save PDF" })).toBeVisible();
  await expect(page.getByText("scenario_not_forecast").first()).toBeVisible();
});

test("free-running runs never show cooling energy", async ({ page }) => {
  await page.goto(`/runs/${RUN}`);
  await expect(page.getByText("Problem surfaces")).toBeVisible();
  await expect(page.getByText(/cooling electricity|kWh elec/i)).toHaveCount(0);
});

for (const width of [390, 820, 1440]) {
  test(`no horizontal page overflow at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    for (const route of PAGES) {
      await page.goto(route);
      await page.waitForLoadState("load");
      await page.waitForTimeout(800);
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
      expect(overflow, `${route} overflows by ${overflow}px`).toBeLessThanOrEqual(0);
    }
  });
}

test("axe: no critical or serious accessibility violations", async ({ page }) => {
  const found: string[] = [];
  for (const route of PAGES) {
    await page.goto(route);
    await page.waitForLoadState("load");
    await page.waitForTimeout(1500);
    const result = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa"]).exclude("canvas").analyze();
    for (const v of result.violations.filter((v) => v.impact === "critical" || v.impact === "serious")) {
      found.push(`${route}: ${v.id} (${v.impact}) ×${v.nodes.length} e.g. ${v.nodes[0]?.target.join(" ")}`);
    }
  }
  expect(found, found.join("\n")).toEqual([]);
});

test("assistant answers suggested questions with grounded, cited values", async ({ page }) => {
  await page.goto(`/runs/${RUN}`);
  await page.getByRole("button", { name: "Where does the heat come from?" }).click();
  await expect(page.getByText("% of heat in").first()).toBeVisible();
  await expect(page.getByText("■ grounded").first()).toBeVisible();
  await page.getByLabel("Ask about this run").fill("why was this recommended?");
  await page.getByRole("button", { name: "Ask", exact: true }).click();
  await expect(page.getByText("is recommended under the").first()).toBeVisible();
});

test("navbar: Learn menu, command palette and new-analysis CTA", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/runs");
  await page.getByRole("button", { name: "Learn" }).click();
  await expect(page.getByRole("link", { name: /Methodology/ })).toBeVisible();
  await page.keyboard.press("Escape");
  await page.keyboard.press("Control+k");
  await page.getByPlaceholder("Go to a page, run, report or assistant…").fill("report two-storey");
  await expect(page.getByRole("option", { name: /Report: Two-storey/ }).first()).toBeVisible();
  await page.keyboard.press("Enter");
  await page.waitForURL(/\/reports\/[0-9a-f]{12}/);
  await expect(page.getByRole("heading", { name: "Action plan" })).toBeVisible();
  await page.getByRole("link", { name: "New analysis" }).first().click();
  await page.waitForURL(/\/analyze/);
});

test("viewer handles packages without a stored hourly series", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  const r = JSON.parse(readFileSync(path.join(process.cwd(), "public", "demo-data", "runs", `${RUN}.json`), "utf8"));
  const noSeries = r.packages.find((p: { heat_balance: unknown }) => p.heat_balance === null).id;
  await page.goto(`/viewer?run=${RUN}&pkg=${noSeries}`);
  await expect(page.getByText("series not stored for this package")).toBeVisible({ timeout: 15_000 });
  expect(errors).toEqual([]);
});
