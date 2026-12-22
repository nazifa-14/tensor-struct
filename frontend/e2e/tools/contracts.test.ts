// Validates every exported demo file against the frontend Zod contracts: node --test e2e/tools/contracts.test.ts
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { Report, Viz, Gates, Catalog, SamplePlan, ClimateFile, RunRow } from "../../src/lib/api.ts";
const dir = new URL("../../public/demo-data/", import.meta.url);
const load = (p: string) => JSON.parse(readFileSync(new URL(p, dir), "utf8"));
const check = (schema: { safeParse: (v: unknown) => { success: boolean; error?: unknown } }, v: unknown, name: string) => {
  const r = schema.safeParse(v);
  assert.ok(r.success, `${name}: ${JSON.stringify((r as { error?: { issues?: unknown } }).error?.issues ?? "").slice(0, 400)}`);
};
test("every demo payload matches its contract", () => {
  for (const f of readdirSync(new URL("runs/", dir))) check(Report, load(`runs/${f}`), f);
  for (const f of readdirSync(new URL("viz/", dir))) check(Viz, load(`viz/${f}`), f);
  for (const row of load("runs.json")) check(RunRow, row, "runs.json");
  check(Gates, load("gates.json"), "gates");
  check(Catalog, load("catalog.json"), "catalog");
  check(SamplePlan, load("sample-plan.json"), "sample-plan");
  for (const f of readdirSync(new URL("climate/", dir))) check(ClimateFile, load(`climate/${f}`), f);
});
