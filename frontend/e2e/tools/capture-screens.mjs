// Takes simple viewport screenshots of the main pages: node e2e/tools/capture-screens.mjs <outDir> [port]
import { chromium } from "@playwright/test";
import { mkdirSync } from "node:fs";

const [, , out, port = "3000"] = process.argv;
const RUN = "4f95ed86a140";
const pages = [
  ["01-home", "/", 3000], ["02-analyze", "/analyze?sample=1", 5000], ["03-findings", `/runs/${RUN}`, 7000],
  ["04-3d-viewer", `/viewer?run=${RUN}&pkg=P015`, 7000], ["05-compare", "/compare", 5000],
  ["06-report", `/reports/${RUN}`, 5000], ["07-validation", "/validation", 4000],
];
mkdirSync(out, { recursive: true });
const browser = await chromium.launch({ args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2, reducedMotion: "reduce" });
// the dev server overlays a Next.js button; hide it
await page.addInitScript(() => document.addEventListener("DOMContentLoaded", () => { const s = document.createElement("style"); s.textContent = "nextjs-portal{display:none!important}"; document.head.append(s); }));
for (const [name, path, ms] of pages) {
  await page.goto(`http://127.0.0.1:${port}${path}`);
  await page.waitForTimeout(ms);
  await page.screenshot({ path: `${out}/${name}.png` });
  console.log("saved", name);
}
await browser.close();
