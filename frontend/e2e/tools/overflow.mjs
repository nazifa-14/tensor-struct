// Lists elements wider than the viewport: node e2e/tools/overflow.mjs <route> [width]
import { chromium } from "@playwright/test";
const [, , route, width = "390"] = process.argv;
const b = await chromium.launch();
const p = await b.newPage({ viewport: { width: Number(width), height: 900 } });
await p.goto(`http://127.0.0.1:${process.env.PORT ?? 3100}${route}`);
await p.waitForTimeout(1500);
console.log(await p.evaluate(() => [...document.querySelectorAll("body *")].filter((e) => e.getBoundingClientRect().right > window.innerWidth + 1)
  .slice(0, 12).map((e) => `${e.tagName.toLowerCase()}.${String(e.className).slice(0, 70)} → ${Math.round(e.getBoundingClientRect().right)}`)));
await b.close();
