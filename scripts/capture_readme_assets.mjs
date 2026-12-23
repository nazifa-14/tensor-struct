/**
 * Capture real README screenshots and demo animations (GIF via ffmpeg, or WebM fallback)
 * against the built Next.js frontend in demo mode.
 *
 * Usage:
 *   node scripts/capture_readme_assets.mjs
 *
 * Prerequisites:
 *   cd frontend && npm ci && npm run build && npx playwright install chromium
 *   (optional) ffmpeg on PATH for WebM -> GIF conversion
 */
import { execFileSync, spawn } from "node:child_process";
import { createRequire } from "node:module";
import { existsSync, mkdirSync, readdirSync, readFileSync, renameSync, rmSync, statSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const FRONTEND = path.join(ROOT, "frontend");
const OUT = path.join(ROOT, "docs", "assets");
const VIDEO_TMP = path.join(OUT, "_tmp_video");
const PORT = Number(process.env.CAPTURE_PORT || 3101);
const BASE_URL = process.env.BASE_URL || `http://127.0.0.1:${PORT}`;

const require = createRequire(import.meta.url);
const { chromium } = require(path.join(FRONTEND, "node_modules", "playwright"));

function findFfmpeg() {
  try {
    const out = execFileSync("ffmpeg", ["-hide_banner", "-muxers"], { encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] });
    if (out.includes(" gif ")) return "ffmpeg";
  } catch {
    // ffmpeg not installed on PATH
  }
  return null;
}

async function waitForServer(url, timeoutMs = 60_000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    try {
      const res = await fetch(url);
      if (res.ok) return;
    } catch {
      // retry
    }
    await new Promise((r) => setTimeout(r, 500));
  }
  throw new Error(`Timed out waiting for ${url}`);
}

async function settle(page, extraMs = 2500) {
  await page.waitForLoadState("load");
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(extraMs);
}

async function setRangeValue(locator, value) {
  await locator.evaluate((el, val) => {
    const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set;
    setter.call(el, String(val));
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
  }, value);
}

function convertWebmToGif(ffmpegBin, webmPath, gifPath) {
  const palette = `${webmPath}.palette.png`;
  const vf = "fps=10,scale=960:-1:flags=lanczos";
  execFileSync(ffmpegBin, ["-y", "-i", webmPath, "-vf", `${vf},palettegen=stats_mode=diff`, palette], { stdio: "inherit" });
  execFileSync(
    ffmpegBin,
    ["-y", "-i", webmPath, "-i", palette, "-lavfi", `${vf} [x]; [x][1:v] paletteuse=dither=bayer:bayer_scale=3`, gifPath],
    { stdio: "inherit" }
  );
  rmSync(palette, { force: true });
}

async function main() {
  mkdirSync(OUT, { recursive: true });
  rmSync(VIDEO_TMP, { recursive: true, force: true });
  mkdirSync(VIDEO_TMP, { recursive: true });

  const runs = JSON.parse(readFileSync(path.join(FRONTEND, "public", "demo-data", "runs.json"), "utf8"));
  const runId = runs[0].run_id;

  let serverProc = null;
  if (!process.env.BASE_URL) {
    const nextBin = path.join(FRONTEND, "node_modules", "next", "dist", "bin", "next");
    serverProc = spawn(process.execPath, [nextBin, "start", "-p", String(PORT)], {
      cwd: FRONTEND,
      env: { ...process.env, NEXT_PUBLIC_DEMO_MODE: "true" },
      stdio: "inherit",
    });
    await waitForServer(BASE_URL);
  }

  const browser = await chromium.launch({
    args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"],
  });

  try {
    // --- Desktop screenshots (1440x900) ---
    const desktop = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    const page = await desktop.newPage();

    // 1. Landing hero
    await page.goto(`${BASE_URL}/`);
    await page.locator("canvas").first().waitFor({ state: "visible", timeout: 25_000 });
    await settle(page, 3000);
    await page.screenshot({ path: path.join(OUT, "landing-hero.png") });

    // 2. Analyze / trace step
    await page.goto(`${BASE_URL}/analyze?sample=1`);
    await page.getByRole("application").waitFor({ state: "visible", timeout: 20_000 });
    await page.locator("canvas").first().waitFor({ state: "visible", timeout: 25_000 });
    await settle(page, 2500);
    await page.screenshot({ path: path.join(OUT, "analyze-trace.png") });

    // 3 & 4. 3D Solid & X-ray views
    await page.goto(`${BASE_URL}/viewer`);
    await page.locator("canvas").first().waitFor({ state: "visible", timeout: 25_000 });
    await settle(page, 2500);
    await page.screenshot({ path: path.join(OUT, "viewer-solid.png") });

    const xraySlider = page.getByLabel("Solid to X-ray");
    await setRangeValue(xraySlider, 1);
    await page.waitForTimeout(1000);
    await page.screenshot({ path: path.join(OUT, "viewer-xray.png") });

    // 5. Findings page (desktop)
    await page.goto(`${BASE_URL}/runs/${runId}`);
    await page.locator("canvas").first().waitFor({ state: "visible", timeout: 25_000 });
    await page.getByText("Problem surfaces").waitFor({ state: "visible", timeout: 15_000 });
    await settle(page, 2500);
    await page.screenshot({ path: path.join(OUT, "findings.png") });

    // 6. Compare / Pareto
    await page.goto(`${BASE_URL}/compare`);
    await page.locator("canvas").first().waitFor({ state: "visible", timeout: 25_000 });
    await settle(page, 2500);
    await page.screenshot({ path: path.join(OUT, "compare.png") });

    // 7. Validation gates page
    await page.goto(`${BASE_URL}/validation`);
    await page.getByRole("heading", { level: 1 }).waitFor({ state: "visible", timeout: 15_000 });
    await page.getByText("Independent validation", { exact: false }).first().waitFor({ state: "visible", timeout: 15_000 });
    await settle(page, 1500);
    await page.screenshot({ path: path.join(OUT, "validation-gates.png") });

    await desktop.close();

    // --- Mobile screenshot (390x844) ---
    const mobile = await browser.newContext({ viewport: { width: 390, height: 844 } });
    const mPage = await mobile.newPage();
    await mPage.goto(`${BASE_URL}/runs/${runId}`);
    await mPage.locator("canvas").first().waitFor({ state: "visible", timeout: 25_000 });
    await settle(mPage, 2500);
    await mPage.screenshot({ path: path.join(OUT, "findings-mobile.png") });
    await mobile.close();

    // --- Demo animations (WebM recorded -> GIF via ffmpeg if available) ---
    const animations = [
      {
        name: "hero-reveal",
        run: async (p) => {
          await p.goto(`${BASE_URL}/`);
          await p.locator("canvas").first().waitFor({ state: "visible", timeout: 25_000 });
          await settle(p, 2200);
          for (let y = 100; y <= 750; y += 65) {
            await p.evaluate((scrollY) => window.scrollTo({ top: scrollY, behavior: "instant" }), y);
            await p.waitForTimeout(180);
          }
          await p.waitForTimeout(900);
          for (let y = 700; y >= 0; y -= 100) {
            await p.evaluate((scrollY) => window.scrollTo({ top: scrollY, behavior: "instant" }), y);
            await p.waitForTimeout(140);
          }
          await p.waitForTimeout(600);
        },
      },
      {
        name: "trace-live-3d",
        run: async (p) => {
          await p.goto(`${BASE_URL}/analyze?sample=1`);
          await p.getByRole("application").waitFor({ state: "visible", timeout: 20_000 });
          await p.locator("canvas").first().waitFor({ state: "visible", timeout: 25_000 });
          await settle(p, 1800);
          await p.getByRole("button", { name: "Window", exact: true }).click();
          const svg = p.getByRole("application");
          const box = await svg.boundingBox();
          if (box) {
            await p.mouse.click(box.x + box.width * 0.5, box.y + box.height * 0.25);
            await p.waitForTimeout(1200);
          }
          await p.getByRole("button", { name: "Next" }).click();
          await p.waitForTimeout(1000);
          await p.getByRole("button", { name: "Confirm geometry", exact: true }).click();
          await p.waitForTimeout(1200);
        },
      },
      {
        name: "interventions-slider",
        run: async (p) => {
          await p.goto(`${BASE_URL}/runs/${runId}`);
          await p.locator("canvas").first().waitFor({ state: "visible", timeout: 25_000 });
          await settle(p, 1800);
          const fins = p.getByRole("checkbox", { name: "External shading fins and overhangs" });
          await fins.click();
          await p.waitForTimeout(1000);
          const slider = p.getByLabel("Hour within the stored hottest two-week window");
          for (const hr of [6, 10, 14, 18, 22]) {
            await setRangeValue(slider, hr);
            await p.waitForTimeout(550);
          }
          await p.getByRole("tab", { name: "Before / after" }).click();
          await p.waitForTimeout(1400);
        },
      },
    ];

    const ffmpegBin = findFfmpeg();
    if (!ffmpegBin) {
      console.log("ffmpeg not found on PATH; saving WebM fallbacks in docs/assets/.");
    } else {
      console.log(`Using ffmpeg: ${ffmpegBin}`);
    }

    for (const anim of animations) {
      const ctx = await browser.newContext({
        viewport: { width: 1280, height: 720 },
        recordVideo: { dir: VIDEO_TMP, size: { width: 960, height: 540 } },
      });
      const vPage = await ctx.newPage();
      await anim.run(vPage);
      const video = vPage.video();
      await ctx.close();
      if (video) {
        const rawPath = await video.path();
        const webmDest = path.join(OUT, `${anim.name}.webm`);
        if (existsSync(webmDest)) rmSync(webmDest);
        renameSync(rawPath, webmDest);
        if (ffmpegBin) {
          const gifDest = path.join(OUT, `${anim.name}.gif`);
          convertWebmToGif(ffmpegBin, webmDest, gifDest);
          rmSync(webmDest, { force: true });
          console.log(`Captured ${anim.name}.gif (${(statSync(gifDest).size / 1024 / 1024).toFixed(2)} MB)`);
        } else {
          console.log(`Captured ${anim.name}.webm (${(statSync(webmDest).size / 1024 / 1024).toFixed(2)} MB)`);
        }
      }
    }
  } finally {
    rmSync(VIDEO_TMP, { recursive: true, force: true });
    await browser.close();
    if (serverProc) serverProc.kill();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
