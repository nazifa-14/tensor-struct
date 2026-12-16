// The single data-source switch. Demo mode reads static JSON exported by scripts/export_demo_data.py;
// live mode calls the FastAPI backend. Every response is validated with Zod before use.
import { useEffect, useState } from "react";
import { z } from "zod";
import { analyse, type Proposal } from "./geometry";

export const DEMO_MODE = process.env.NEXT_PUBLIC_DEMO_MODE !== "false";
const API_BASE = (process.env.NEXT_PUBLIC_API_BASE_URL ?? "").replace(/\/$/, "");
const RUN_ID = /^[0-9a-f]{12}$/;

const num = z.number();
const Objective = z.object({ key: z.string(), label: z.string(), unit: z.string() });
const Mode = z.enum(["free_running", "conditioned"]);
const FacadeKey = z.enum(["N", "E", "S", "W"]);
const Facades = z.object({ N: num, E: num, S: num, W: num });
const Percentiles = z.object({ p10: num, p50: num, p90: num, n: num });
const Pt = z.tuple([num, num]);

export const RunRow = z.object({
  run_id: z.string(),
  name: z.string(),
  mode: Mode,
  scenario_tag: z.string(),
  objective: Objective,
  baseline_objective: num,
  best_pareto_objective: num,
  n_packages: num,
  n_pareto: num,
  geometry_kind: z.enum(["traced", "rectangle"]),
  input_sha256: z.string(),
  output_sha256: z.string(),
  created_at: z.string(),
});

const HeatBalance = z.object({
  hours: num,
  kwh: z.object({ roof: num, walls: num, windows: num, ventilation: num, internal: num }),
  by_surface: z.array(z.object({ id: z.string(), group: z.string(), facade: FacadeKey.nullable(), kwh: num })),
});

export const Package = z.object({
  id: z.string(),
  interventions: z.array(z.string()),
  cost_bdt: z.object({ low: num, likely: num, high: num }),
  metrics: z.record(num),
  objective: num,
  pareto: z.boolean(),
  uncertainty: Percentiles.nullable(),
  heat_balance: HeatBalance,
});

const CatalogItem = z.object({
  id: z.string(),
  label: z.string(),
  effect: z.record(num),
  quantity: z.string(),
  cost_bdt_per_unit: z.tuple([num, num]),
  modes: z.array(z.string()),
});

export const Catalog = z.object({
  version: z.string(),
  price_basis: z.string(),
  items: z.array(CatalogItem),
  provenance: z.record(z.string()),
});

export const Report = z.object({
  schema_version: z.literal("report/2"),
  run_id: z.string(),
  name: z.string(),
  mode: Mode,
  engine_versions: z.record(z.string()),
  catalog_version: z.string(),
  input: z.record(z.union([z.string(), num])),
  geometry_summary: z.object({
    footprint_area_m2: num,
    equivalent_rectangle_m: Pt,
    equivalent_area_ratio: num,
    facade_length_m: Facades,
    wwr: Facades,
    n_windows: num,
    n_rooms: num,
  }).nullable(),
  geometry_sha256: z.string().nullable(),
  input_sha256: z.string(),
  output_sha256: z.string(),
  created_at: z.string(),
  scenario: z.object({ tag: z.string(), scenario_not_forecast: z.literal(true), climate: z.record(z.unknown()) }),
  objective: Objective,
  baseline_id: z.string(),
  packages: z.array(Package),
  heat_balance_basis: z.string(),
  uncertainty_method: z.object({ method: z.string(), samples: num, inputs: z.array(z.string()) }),
  sensitivity: z.object({
    method: z.string(),
    objective: z.string(),
    rows: z.array(z.object({ input: z.string(), kind: z.string(), low: num, high: num, objective_low: num, objective_high: num, swing: num })),
  }),
  quantities: z.record(num),
  catalog: z.object({ items: z.array(CatalogItem), provenance: z.record(z.string()), price_basis: z.string() }),
  flags: z.array(z.string()),
  assumptions: z.array(z.string()),
  limitations: z.array(z.string()),
});

const Opening = z.object({ edge: num, offset_m: num, width_m: num, height_m: num.optional(), sill_m: num.optional() });

export const Viz = z.object({
  schema_version: z.literal("viz/2"),
  run_id: z.string(),
  input_sha256: z.string(),
  output_sha256: z.string(),
  engine_versions: z.record(z.string()),
  scenario_tag: z.string(),
  scenario_not_forecast: z.literal(true),
  geometry: z.object({
    kind: z.enum(["traced", "rectangle"]),
    label: z.string(),
    floors: num,
    floor_height_m: num,
    footprint: z.array(Pt),
    facades: z.array(z.object({
      edge: num, length_m: num, facade: FacadeKey, irradiation_kwh_m2: num, exposure_class: z.enum(["high", "medium", "low"]),
    })),
    windows: z.array(Opening).nullable(),
    doors: z.array(Opening),
    rooms: z.array(z.object({ name: z.string(), polygon: z.array(Pt) })),
    wwr: Facades,
    engine_rectangle_m: Pt,
  }),
  zones: z.array(z.object({ id: z.string(), label: z.string(), floors: z.array(num) })),
  series: z.object({
    units: z.object({ temperature: z.literal("degC"), ach: z.literal("1/h") }),
    step_hours: num,
    start_doy: num,
    start_hour: num,
    hours: num,
    hour: z.array(num),
    t_out: z.array(num),
    comfort_upper: z.array(num).nullable(),
    zone_t: z.record(z.array(num)),
    ach: z.record(z.array(num)),
  }),
  daily: z.object({
    days: num,
    t_out_max: z.array(num),
    t_out_min: z.array(num),
    comfort_upper: z.array(num).nullable(),
    zone_t_max: z.record(z.array(num)),
  }),
  sun: z.object({ alt_deg: z.array(num), az_deg: z.array(num) }),
  interventions: z.record(z.string()),
  packages: z.record(z.array(z.string())),
});

export const GateStatus = z.enum(["passed", "partial", "pending", "unverified", "failed"]);
export const Gates = z.object({
  gates: z.array(z.object({
    id: z.string(),
    name: z.string(),
    status: GateStatus,
    summary: z.string(),
    qualifier: z.string().optional(),
    evidence: z.array(z.record(z.unknown())),
  })),
  engine_versions: z.record(z.string()),
  catalog_version: z.string(),
  snapshot: z.object({ commit: z.string(), dirty: z.boolean().nullable(), source: z.string(), evaluated_at: z.string() }),
});

export const SamplePlan = z.object({
  proposal: z.custom<Proposal>((v) => typeof v === "object" && v !== null),
  geometry_sha256: z.string(),
  run_id: z.string(),
  name: z.string(),
  mode: Mode,
  image: z.string(),
  scale_px_per_m: num,
  origin_px: Pt,
  input_defaults: z.record(num),
});

const Confirmed = z.object({ confirmed: z.literal(true), geometry_sha256: z.string(), engine_fields: z.record(num) });
const UploadOk = z.object({ ok: z.literal(true), content_type: z.string(), bytes: num });

export type RunRow = z.infer<typeof RunRow>;
export type Package = z.infer<typeof Package>;
export type Report = z.infer<typeof Report>;
export type Viz = z.infer<typeof Viz>;
export type Gates = z.infer<typeof Gates>;
export type GateStatus = z.infer<typeof GateStatus>;
export type Catalog = z.infer<typeof Catalog>;
export type SamplePlan = z.infer<typeof SamplePlan>;
export type Confirmation = { geometry_sha256: string | null; local: boolean };

const url = (demo: string, live: string) => (DEMO_MODE ? demo : `${API_BASE}${live}`);

async function parse<S extends z.ZodTypeAny>(res: Response, schema: S): Promise<z.infer<S>> {
  if (!res.ok) {
    const detail = await res.json().then((b) => (typeof b?.detail === "string" ? b.detail : ""), () => "");
    throw new Error(detail || (res.status === 404 ? "Not found" : `Request failed (${res.status})`));
  }
  const parsed = schema.safeParse(await res.json());
  if (!parsed.success) throw new Error("Data did not match the expected format");
  return parsed.data;
}

const get = <S extends z.ZodTypeAny>(path: string, schema: S) => fetch(path).then((r) => parse(r, schema));

function checkId(id: string) {
  if (!RUN_ID.test(id)) throw new Error("Not found");
  return id;
}

const SIGNATURES: [number[], string][] = [
  [[0x89, 0x50, 0x4e, 0x47], "image/png"],
  [[0xff, 0xd8, 0xff], "image/jpeg"],
  [[0x25, 0x50, 0x44, 0x46], "application/pdf"],
];

/** Same checks as POST /api/v1/uploads/validate: size and file signature, not the file name. */
async function validateLocally(file: File) {
  if (file.size === 0) throw new Error("The file is empty.");
  if (file.size > 10 * 1024 * 1024) throw new Error("The file is larger than 10 MB.");
  const head = new Uint8Array(await file.slice(0, 12).arrayBuffer());
  const webp = String.fromCharCode(...head.slice(0, 4)) === "RIFF" && String.fromCharCode(...head.slice(8, 12)) === "WEBP";
  const kind = webp ? "image/webp" : SIGNATURES.find(([sig]) => sig.every((b, i) => head[i] === b))?.[1];
  if (!kind) throw new Error("Unsupported file. Use PNG, JPEG, WebP or PDF.");
  return { ok: true as const, content_type: kind, bytes: file.size };
}

export const api = {
  runs: () => get(url("/demo-data/runs.json", "/api/v1/runs"), z.array(RunRow)),
  run: async (id: string) => get(url(`/demo-data/runs/${checkId(id)}.json`, `/api/v1/runs/${id}`), Report),
  viz: async (id: string) => get(url(`/demo-data/viz/${checkId(id)}.json`, `/api/v1/runs/${id}/viz`), Viz),
  gates: () => get(url("/demo-data/gates.json", "/api/v1/gates"), Gates),
  catalog: () => get(url("/demo-data/catalog.json", "/api/v1/catalog"), Catalog),
  samplePlan: () => get("/demo-data/sample-plan.json", SamplePlan),

  validateUpload: async (file: File) => {
    if (DEMO_MODE) return validateLocally(file);
    const res = await fetch(`${API_BASE}/api/v1/uploads/validate`, { method: "POST", body: file, headers: { "Content-Type": file.type || "application/octet-stream" } });
    return parse(res, UploadOk);
  },

  /** Live: the backend confirms and returns the hash a run must carry. Demo: checked locally, nothing stored. */
  confirmGeometry: async (proposal: Proposal): Promise<Confirmation> => {
    if (DEMO_MODE) {
      const a = analyse(proposal);
      if (!a.ok) throw new Error(a.errors.join(" "));
      return { geometry_sha256: null, local: true };
    }
    const res = await fetch(`${API_BASE}/api/v1/buildings/confirm-geometry`, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(proposal),
    });
    const c = await parse(res, Confirmed);
    return { geometry_sha256: c.geometry_sha256, local: false };
  },

  createRun: async (input: Record<string, unknown>) => {
    if (DEMO_MODE) throw new Error("Demo mode cannot run new analyses");
    const res = await fetch(`${API_BASE}/api/v1/runs`, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(input),
    });
    return parse(res, Report);
  },
};

export type Loaded<T> = { data?: T; error?: string };

/** Fetch once per key. `key` must change whenever the request changes; null skips. */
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
