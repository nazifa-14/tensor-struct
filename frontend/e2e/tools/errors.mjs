// Lists console and page errors for a route: node e2e/tools/errors.mjs <route> [port]
import { chromium } from "@playwright/test";
const [, , route, port = "3100"] = process.argv;
const b = await chromium.launch({ args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"] });
const p = await b.newPage({ viewport: { width: 1440, height: 900 } });
p.on("pageerror", (e) => console.log("pageerror:", String(e).slice(0, 300)));
p.on("console", (m) => m.type() === "error" && console.log("console:", m.text().slice(0, 300)));
await p.goto(`http://127.0.0.1:${port}${route}`);
await p.waitForTimeout(5000);
console.log("text:", (await p.locator("main").innerText()).slice(0, 400).replace(/\n/g, " | "));
await b.close();
