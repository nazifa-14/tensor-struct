// Screenshot of the trace and confirm steps with the sample plan: node e2e/tools/trace-shot.mjs <outdir>
import { chromium } from "@playwright/test";
const out = process.argv[2];
const b = await chromium.launch({ args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
const p = await b.newPage({ viewport: { width: 1440, height: 1000 } });
await p.goto(`http://127.0.0.1:${process.env.PORT ?? 3100}/analyze`);
await p.getByRole("button", { name: "Use the sample building" }).click();
await p.waitForTimeout(5000);
await p.screenshot({ path: `${out}/analyze-trace-desktop.png` });
await p.getByRole("button", { name: "Next" }).click();
await p.getByRole("button", { name: "Confirm geometry", exact: true }).click();
await p.waitForTimeout(4000);
await p.screenshot({ path: `${out}/analyze-confirm-desktop.png` });
await b.close();
