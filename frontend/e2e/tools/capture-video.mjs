// Captures real product screens for the pitch video: node e2e/tools/capture-video.mjs <outDir> [port]
import { chromium } from "@playwright/test";
import { mkdirSync } from "node:fs";

const [, , out, port = "3100"] = process.argv;
const RUN = "4f95ed86a140"; // sample apartment, traced plan, budget 150,000 BDT
const base = `http://127.0.0.1:${port}`;
mkdirSync(out, { recursive: true });
const browser = await chromium.launch({ args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 });
const settle = (ms = 3500) => page.waitForTimeout(ms);
const shot = async (name, locator) => { await locator.scrollIntoViewIfNeeded(); await settle(600); await locator.screenshot({ path: `${out}/${name}.png` }); console.log("saved", name); };
const card = (title) => page.locator("section").filter({ has: page.getByRole("heading", { name: title, exact: true }) }).last();

// 1. building input: dimensions form and context (climate preview, building type)
await page.goto(`${base}/analyze`);
await settle(1500);
await page.getByText("No drawing? Enter dimensions instead").click();
await shot("input-dimensions", page.locator("details").first());
await page.goto(`${base}/analyze?sample=1`);
await settle(4000);
await page.screenshot({ path: `${out}/analyze-trace.png` }); console.log("saved analyze-trace");
await page.getByRole("button", { name: "Next" }).click();
await page.getByRole("button", { name: "Confirm geometry", exact: true }).click();
await settle(2500);
await page.getByRole("button", { name: "Next" }).click();
await settle(2500);
await shot("input-climate", card("Location, climate and scenario"));
await shot("input-run", card("Name and operating mode"));
await shot("input-budget", card("Budget and priority"));

// 2. findings workspace and its parts
await page.goto(`${base}/runs/${RUN}`);
await settle(6000);
await page.screenshot({ path: `${out}/findings-workspace.png` }); console.log("saved findings-workspace");
await shot("card-recommendation", card("What to do first"));
await shot("card-surfaces", card("Problem surfaces"));
await shot("card-heat", card("Heat-gain breakdown"));
await shot("card-pareto", card("Cost versus performance"));
await shot("card-climate", card("Outdoor conditions"));
await page.getByRole("button", { name: "Why was this package recommended?" }).click();
await settle(1500);
await shot("card-assistant", card("Engineering assistant"));

// 3. the 3D model: baseline, then interventions added one by one, then before/after
await page.setViewportSize({ width: 1440, height: 1000 });
for (const pkg of ["P000", "P001", "P010", "P046", "P132", "P015"]) {
  await page.goto(`${base}/viewer?run=${RUN}&pkg=${pkg}`);
  await settle(6500);
  await shot(`model-${pkg}`, page.locator("figure").first());
}
await page.getByRole("tab", { name: "Before / after" }).click();
await settle(6000);
await shot("model-before-after", page.locator("figure").first());
await browser.close();
