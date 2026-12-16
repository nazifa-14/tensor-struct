// Hero at rest and mid-scroll: node e2e/tools/hero-scroll.mjs <outdir>
import { chromium } from "@playwright/test";
const out = process.argv[2];
const b = await chromium.launch({ args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
const p = await b.newPage({ viewport: { width: 1440, height: 900 } });
await p.goto(`http://127.0.0.1:${process.env.PORT ?? 3000}/`);
await p.waitForTimeout(6000);
await p.screenshot({ path: `${out}/hero-solid-desktop.png` });
await p.mouse.wheel(0, 520);
await p.waitForTimeout(2500);
await p.screenshot({ path: `${out}/hero-xray-desktop.png` });
await b.close();
