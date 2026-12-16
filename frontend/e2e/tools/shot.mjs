// Ad-hoc screenshot: node e2e/tools/shot.mjs <path> <out.png> [width] [selector]
import { chromium } from "@playwright/test";
const [, , route, out, width = "1440", selector] = process.argv;
const b = await chromium.launch({ args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
const p = await b.newPage({ viewport: { width: Number(width), height: 900 } });
const errors = [];
p.on("console", (m) => m.type() === "error" && errors.push(m.text().slice(0, 200)));
p.on("pageerror", (e) => errors.push(String(e).slice(0, 200)));
await p.goto(`http://127.0.0.1:${process.env.PORT ?? 3000}${route}`);
await p.waitForTimeout(Number(process.env.WAIT ?? 6000));
const el = selector ? p.locator(selector).first() : p;
await el.screenshot({ path: out });
console.log(errors.length ? errors : "no console errors");
await b.close();
