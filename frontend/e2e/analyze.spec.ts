import { expect, test, type Page } from "@playwright/test";

async function clickPlan(page: Page, [x, y]: [number, number], size: { w: number; h: number }) {
  const svg = page.getByRole("application");
  const box = (await svg.boundingBox())!;
  await page.mouse.click(box.x + (x / size.w) * box.width, box.y + (y / size.h) * box.height);
}

async function finishAndReplay(page: Page) {
  await page.getByRole("button", { name: "Next" }).click();
  await expect(page.getByText("Geometry unconfirmed").first()).toBeVisible();
  await expect(page.getByRole("button", { name: "Confirm geometry to continue" })).toBeDisabled();
  await page.getByRole("button", { name: "Confirm geometry", exact: true }).click();
  await expect(page.getByText("Geometry confirmed").first()).toBeVisible();
  await page.getByRole("button", { name: "Next" }).click();
  await expect(page.getByText("Location, climate and scenario")).toBeVisible();
  await page.getByRole("button", { name: "Next" }).click();
  await page.getByRole("button", { name: "Replay precomputed run" }).click();
  await page.waitForURL(/\/runs\/[0-9a-f]{12}\?replay=/, { timeout: 20_000 });
}

test("sample building: trace, confirm, replay, findings", async ({ page }) => {
  await page.goto("/analyze");
  await page.getByRole("button", { name: "Use the sample building" }).click();
  await expect(page.getByRole("application")).toBeVisible();
  await expect(page.locator("canvas").first()).toBeVisible({ timeout: 20_000 });
  await finishAndReplay(page);
  expect(page.url()).toContain("replay=exact");
  await expect(page.getByText("This stored run used exactly the inputs you confirmed")).toBeVisible();
  await expect(page.getByText("Problem surfaces")).toBeVisible();
});

test("uploaded plan: scale, trace outline and window, confirm, replay", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 1400 });
  await page.goto("/analyze");
  const dataUrl = await page.evaluate(() => {
    const c = document.createElement("canvas");
    c.width = 400; c.height = 300;
    const g = c.getContext("2d")!;
    g.fillStyle = "#fff"; g.fillRect(0, 0, 400, 300);
    g.strokeStyle = "#000"; g.lineWidth = 4; g.strokeRect(40, 40, 300, 200);
    return c.toDataURL("image/png");
  });
  await page.locator('input[type="file"]').setInputFiles({ name: "plan.png", mimeType: "image/png", buffer: Buffer.from(dataUrl.split(",")[1], "base64") });
  await expect(page.getByText("Scale and north").last()).toBeVisible();
  const size = { w: 400, h: 300 };
  await clickPlan(page, [40, 40], size);
  await clickPlan(page, [340, 40], size);
  await page.getByLabel("Distance between points (m)").fill("15");
  await page.getByRole("button", { name: "Apply scale" }).click();
  await expect(page.getByText("20.00 px per metre")).toBeVisible();
  await page.getByRole("button", { name: "Next" }).click();

  await page.getByRole("button", { name: "Suggest outline from image" }).click();
  await expect(page.getByText(/Suggested a rectangular outline \(confidence \d+%\)/)).toBeVisible();
  await expect(page.getByText("15.00 m").first()).toBeVisible();
  await page.getByRole("button", { name: "Clear outline" }).click();
  await page.getByRole("button", { name: "Outline", exact: true }).click();
  for (const p of [[40, 40], [340, 40], [340, 240], [40, 240], [40, 40]] as [number, number][]) await clickPlan(page, p, size);
  await expect(page.getByText("15.00 m").first()).toBeVisible();
  await page.getByRole("button", { name: "Window", exact: true }).click();
  await clickPlan(page, [190, 41], size);
  await expect(page.getByText("window 1 · wall 1")).toBeVisible();
  await page.keyboard.press("Control+z");
  await expect(page.getByText("window 1 · wall 1")).toHaveCount(0);
  await page.keyboard.press("Control+Shift+z");
  await expect(page.locator("canvas").first()).toBeVisible({ timeout: 20_000 });
  await finishAndReplay(page);
  expect(page.url()).toContain("replay=substitute");
  await expect(page.getByText("Your traced building was not simulated")).toBeVisible();
});


test("no drawing: dimensions create an editable plan that confirms and replays", async ({ page }) => {
  await page.goto("/analyze");
  await page.getByText("No drawing? Enter dimensions instead").click();
  await page.getByLabel("Width, east–west (m)").fill("12");
  await page.getByLabel("Floors").first().fill("4");
  await page.getByRole("button", { name: "Create plan" }).click();
  await expect(page.getByText("Geometry unconfirmed").first()).toBeVisible();
  await expect(page.locator("canvas").first()).toBeVisible({ timeout: 20_000 });
  await page.getByRole("button", { name: "Confirm geometry", exact: true }).click();
  await expect(page.getByText("Geometry confirmed").first()).toBeVisible();
  await page.getByRole("button", { name: "Next" }).click();
  await page.getByLabel("Building type").selectOption("office");
  await page.getByLabel(/Heatwave stress test/).check();
  await expect(page.getByText("heatwave", { exact: false }).first()).toBeVisible();
  await page.getByRole("button", { name: "Next" }).click();
  await page.getByRole("button", { name: "Replay precomputed run" }).click();
  await page.waitForURL(/replay=substitute/, { timeout: 20_000 });
});

test("one-click sample from a link", async ({ page }) => {
  await page.goto("/analyze?sample=1");
  await expect(page.getByRole("application")).toBeVisible({ timeout: 15_000 });
  await expect(page.getByText("Trace the building")).toBeVisible();
});
