// Captures full-viewport product screens, element rects and a 3D turntable for the pitch film:
// node e2e/tools/capture-film.mjs <outDir> [port]   (rects.json holds CSS-px boxes; images are 2x)
import { chromium } from "@playwright/test";
import { mkdirSync, writeFileSync } from "node:fs";

const [, , out, port = "3000"] = process.argv;
const RUN = "4f95ed86a140";
const base = `http://127.0.0.1:${port}`;
mkdirSync(`${out}/turn`, { recursive: true });
const browser = await chromium.launch({ args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2, reducedMotion: "reduce" });
// the dev server overlays a Next.js button; hide it
await page.addInitScript(() => document.addEventListener("DOMContentLoaded", () => { const s = document.createElement("style"); s.textContent = "nextjs-portal{display:none!important}"; document.head.append(s); }));
const wait = (ms) => page.waitForTimeout(ms);
const rects = {};
const box = async (name, loc) => { const b = await loc.boundingBox(); if (!b) throw new Error(`no box for ${name}`); rects[name] = b; };
const screen = async (name) => { await wait(700); await page.screenshot({ path: `${out}/${name}.png` }); console.log("saved", name); };
const top = async (loc, y = 90) => { await loc.evaluate((el, y) => window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY - y), y); await wait(500); };
const card = (title) => page.locator("section").filter({ has: page.getByRole("heading", { name: title, exact: true }) }).last();

// 1. building input
await page.goto(`${base}/analyze`); await wait(2500);
await page.getByText("No drawing? Enter dimensions instead").click();
await top(page.getByText("No drawing? Enter dimensions instead"), 140);
for (const [k, l] of [["width", "Width, east–west (m)"], ["depth", "Depth, north–south (m)"], ["floors", "Floors"], ["north", "North, ° clockwise from plan top"]]) await box(`dims.${k}`, page.getByLabel(l, { exact: true }));
await box("dims.form", page.locator("details").first());
await screen("scr-dims");

await page.goto(`${base}/analyze?sample=1`); await wait(5000);
await page.getByRole("button", { name: "Next", exact: true }).click();
await page.getByRole("button", { name: "Confirm geometry", exact: true }).click(); await wait(2500);
await page.getByRole("button", { name: "Next", exact: true }).click(); await wait(3000);
const shotCard = async (name, title, fields = {}) => {
  const c = card(title); await top(c); await box(`${name}.card`, c);
  for (const [k, l] of Object.entries(fields)) await box(`${name}.${k}`, c.getByLabel(l, { exact: false }).first());
  await screen(`scr-${name}`);
};
await shotCard("construct", "Construction and materials", { roof: "Roof solar absorptance", wall: "Wall U-value", roofu: "Roof U-value" });
await shotCard("openings", "Glazing, shading and ventilation", { shgc: "Glazing SHGC", shade: "Existing shading factor" });
await shotCard("climate", "Location, climate and scenario");
const mode = card("Name and operating mode"); await top(mode); await box("mode.card", mode);
await box("mode.ac", mode.getByText("Air-conditioned", { exact: false })); await screen("scr-mode");
const budget = card("Budget and priority"); await top(budget); await box("budget.card", budget);
const binput = budget.getByLabel("Budget for retrofit", { exact: false });
await box("budget.input", binput); await screen("scr-budget");
await binput.fill(""); await screen("scr-budget-empty");

// 2. findings workspace and its cards (viewport shots)
await page.goto(`${base}/runs/${RUN}`); await wait(7000);
await box("work.model", page.locator("figure").first()); await screen("scr-work");
for (const [name, title] of [["surfaces", "Problem surfaces"], ["heat", "Heat-gain breakdown"], ["pareto", "Cost versus performance"], ["rec", "What to do first"]]) {
  const c = card(title); await top(c); await box(`${name}.card`, c); await screen(`scr-${name}`);
}

// 3. intervention catalog (taller, so all four intervention families fit)
await page.setViewportSize({ width: 1440, height: 1120 });
await page.goto(`${base}/catalog`); await wait(3000);
const table = page.locator("table").first(); await top(table, 60); await box("catalog.table", table);
const rows = await table.locator("tbody tr").all();
rects["catalog.rows"] = [];
for (const r of rows) { const b = await r.boundingBox(); if (b && b.y < 1120) rects["catalog.rows"].push({ text: (await r.locator("td").first().innerText()).split("\n")[0], ...b }); }
await screen("scr-catalog");
await page.setViewportSize({ width: 1440, height: 900 });

// 4. turntable of the product model: X-ray then solid, orbiting by drag
await page.setViewportSize({ width: 1440, height: 1000 });
await page.goto(`${base}/viewer?run=${RUN}&pkg=P000`); await wait(7000);
const canvas = page.locator("figure canvas").first();
const cb = await canvas.boundingBox(); rects["turn.canvas"] = cb;
const xray = page.getByLabel("Solid to X-ray");
const cx = cb.x + cb.width / 2, cy = cb.y + cb.height / 2;
let f = 0;
for (const [x, n] of [[1, 45], [0, 45]]) {
  await xray.fill(String(x)); await wait(800);
  for (let i = 0; i < n; i++) {
    await page.mouse.move(cx, cy); await page.mouse.down(); await page.mouse.move(cx - 9, cy, { steps: 3 }); await page.mouse.up();
    await wait(120);
    await canvas.screenshot({ path: `${out}/turn/t${String(f++).padStart(3, "0")}.png` });
  }
}
console.log("turntable frames", f);
writeFileSync(`${out}/rects.json`, JSON.stringify(rects, null, 1));
await browser.close();
