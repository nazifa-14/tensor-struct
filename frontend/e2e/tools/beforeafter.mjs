// Composes docs/ui/screens/before-after-3d.png from the before and phase-3 run screenshots.
import { chromium } from "@playwright/test";
import { readFileSync } from "node:fs";
import path from "node:path";
const dir = path.resolve("..", "docs", "ui", "screens");
const img = (f) => `data:image/png;base64,${readFileSync(path.join(dir, f)).toString("base64")}`;
const b = await chromium.launch();
const p = await b.newPage({ viewport: { width: 1600, height: 760 } });
await p.setContent(`<body style="margin:0;font:14px monospace;background:#f7f3eb;display:flex;gap:16px;padding:16px">
${[["Before (commit e444813)", "before/run-desktop.png"], ["After (phase 3)", "phase3/run-desktop.png"]].map(([t, f]) =>
  `<figure style="margin:0;flex:1"><figcaption style="margin-bottom:8px">${t}</figcaption><div style="height:680px;overflow:hidden;border:1px solid #d6d0c4"><img src="${img(f)}" style="width:100%;margin-top:-380px"></div></figure>`).join("")}</body>`);
await p.screenshot({ path: path.join(dir, "before-after-3d.png") });
await b.close();
