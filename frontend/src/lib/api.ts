// The single data-source switch. Demo mode reads static JSON exported by scripts/export_demo_data.py;
// live mode calls the FastAPI backend. Every response is validated with Zod before use.
import { useEffect, useState } from "react";
import { z } from "zod";

export const DEMO_MODE = process.env.NEXT_PUBLIC_DEMO_MODE !== "false";
const API_BASE = (process.env.NEXT_PUBLIC_API_BASE_URL ?? "").replace(/\/$/, "");
const RUN_ID = /^[0-9a-f]{12}$/;

const Objective = z.object({ key: z.string(), label: z.string(), unit: z.string() });
const Mode = z.enum(["free_running", "conditioned"]);
const Facades = z.object({ N: z.number(), E: z.number(), S: z.number(), W: z.number() });
const Percentiles = z.object({ p10: z.number(), p50: z.number(), p90: z.number(), n: z.number() });

export const RunRow = z.object({
  run_id: z.string(),
  name: z.string(),
  mode: Mode,
  scenario_tag: z.string(),
  objective: Objective,
  baseline_objective: z.number(),
  best_pareto_objective: z.number(),
  n_packages: z.number(),
  n_pareto: z.number(),
  input_sha256: z.string(),
  output_sha256: z.string(),
  created_at: z.string(),
});

export const Package = z.object({
  id: z.string(),
  interventions: z.array(z.string()),
  cost_bdt: z.object({ low: z.number(), high: z.number() }),
  metrics: z.record(z.number()),
  objective: z.number(),
  pareto: z.boolean(),
  uncertainty: Percentiles.nullable(),
});

const CatalogItem = z.object({
  id: z.string(),
  label: z.string(),
  effect: z.record(z.number()),
  quantity: z.string(),
  cost_bdt_per_unit: z.tuple([z.number(), z.number()]),
  modes: z.array(z.string()),
});

export const Catalog = z.object({
  version: z.string(),
  price_basis: z.string(),
  items: z.array(CatalogItem),
  provenance: z.record(z.string()),
});

export const Report = z.object({
  schema_version: z.literal("report/1"),
  run_id: z.string(),
  name: z.string(),
  mode: Mode,
  engine_versions: z.record(z.string()),
  catalog_version: z.string(),
  input: z.record(z.union([z.string(), z.number()])),
  input_sha256: z.string(),
  output_sha256: z.string(),
  created_at: z.string(),
  scenario: z.object({ tag: z.string(), scenario_not_forecast: z.literal(true), climate: z.record(z.unknown()) }),
  objective: Objective,
  baseline_id: z.string(),
  packages: z.array(Package),
  uncertainty_method: z.object({ method: z.string(), samples: z.number(), inputs: z.array(z.string()) }),
  quantities: z.record(z.number()),
  catalog: z.object({ items: z.array(CatalogItem), provenance: z.record(z.string()), price_basis: z.string() }),
  flags: z.array(z.string()),
  assumptions: z.array(z.string()),
  limitations: z.array(z.string()),
});

export const Viz = z.object({
  schema_version: z.literal("viz/1"),
  run_id: z.string(),
  input_sha256: z.string(),
  output_sha256: z.string(),
  building: z.object({
    width_m: z.number(),
    depth_m: z.number(),
    floors: z.number(),
    floor_height_m: z.number(),
    wwr: Facades,
  }),
  facade_irradiation_kwh_m2: Facades,
  series: z.object({
    step_hours: z.number(),
    start_doy: z.number(),
    units: z.literal("degC"),
    hour: z.array(z.number()),
    t_out: z.array(z.number()),
    comfort_upper: z.array(z.number()).nullable(),
    t_in: z.record(z.array(z.number())),
  }),
  sun: z.object({ alt_deg: z.array(z.number()), az_deg: z.array(z.number()) }),
  packages: z.record(z.array(z.string())),
});

export const GateStatus = z.enum(["passed", "partial", "pending", "unverified", "failed"]);
export const Gates = z.object({
  gates: z.array(
    z.object({
      id: z.string(),
      name: z.string(),
      status: GateStatus,
      summary: z.string(),
      qualifier: z.string().optional(),
      evidence: z.array(z.record(z.unknown())),
    }),
  ),
  engine_versions: z.record(z.string()),
  catalog_version: z.string(),
  snapshot: z.object({
    commit: z.string(),
    dirty: z.boolean().nullable(),
    source: z.string(),
    evaluated_at: z.string(),
  }),
});

export type RunRow = z.infer<typeof RunRow>;
export type Package = z.infer<typeof Package>;
export type Report = z.infer<typeof Report>;
export type Viz = z.infer<typeof Viz>;
export type Gates = z.infer<typeof Gates>;
export type GateStatus = z.infer<typeof GateStatus>;
export type Catalog = z.infer<typeof Catalog>;

const url = (demo: string, live: string) => (DEMO_MODE ? demo : `${API_BASE}${live}`);

async function get<S extends z.ZodTypeAny>(path: string, schema: S): Promise<z.infer<S>> {
  const res = await fetch(path);
  if (!res.ok) throw new Error(res.status === 404 ? "Not found" : `Request failed (${res.status})`);
  const parsed = schema.safeParse(await res.json());
  if (!parsed.success) throw new Error("Data did not match the expected format");
  return parsed.data;
}

function checkId(id: string) {
  if (!RUN_ID.test(id)) throw new Error("Not found");
  return id;
}

export const api = {
  runs: () => get(url("/demo-data/runs.json", "/api/v1/runs"), z.array(RunRow)),
  run: async (id: string) => get(url(`/demo-data/runs/${checkId(id)}.json`, `/api/v1/runs/${id}`), Report),
  viz: async (id: string) => get(url(`/demo-data/viz/${checkId(id)}.json`, `/api/v1/runs/${id}/viz`), Viz),
  gates: () => get(url("/demo-data/gates.json", "/api/v1/gates"), Gates),
  catalog: () => get(url("/demo-data/catalog.json", "/api/v1/catalog"), Catalog),
};

export type Loaded<T> = { data?: T; error?: string };

/** Fetch once per key. `key` must change whenever the request changes. */
export function useData<T>(key: string | null, load: () => Promise<T>): Loaded<T> {
  const [state, setState] = useState<Loaded<T> & { key?: string | null }>({});
  useEffect(() => {
    if (key === null) return;
    let live = true;
    load().then(
      (data) => live && setState({ data, key }),
      (e: unknown) => live && setState({ error: e instanceof Error ? e.message : String(e), key }),
    );
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- key identifies the request
  }, [key]);
  return state.key === key ? state : {};
}
