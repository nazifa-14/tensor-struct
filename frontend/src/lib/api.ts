// The single data-source switch. Demo mode reads static JSON exported by scripts/export_demo_data.py;
// live mode calls the FastAPI backend. Every response is validated with Zod before use.
import { useEffect, useState } from "react";
import { z } from "zod";
import { analyse, type Proposal } from "./geometry.ts";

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
  building_type: z.string(),
  recommended_id: z.string().nullable(),
  input_quality: z.enum(["high", "medium", "low"]),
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
  heat_balance: HeatBalance.nullable(),
  within_budget: z.boolean().nullable(),
});

const CatalogItem = z.object({
  id: z.string(),
  label: z.string(),
  effect: z.record(num),
  quantity: z.string(),
  cost_bdt_per_unit: z.tuple([num, num]),
  modes: z.array(z.string()),
  excludes: z.array(z.string()),
  applicability: z.string(),
  maintenance: z.string(),
  limitations: z.string(),
});

export const Climate = z.object({
  days: num, scenario: z.string(), t_out_max_c: num, mean_daily_max_c: num, mean_daily_min_c: num,
  rh_day_mean_pct: num, rh_night_mean_pct: num, night_hours_rh_above_85_pct: num, wind_mean_m_s: num,
  wind_prevailing_deg: num, wind_prevailing: z.string(), ghi_kwh_m2_day: num, heatwave_days: z.array(num),
  missing_hours: num, measured: z.literal(false),
});

export const Catalog = z.object({
  version: z.string(),
  price_basis: z.string(),
  items: z.array(CatalogItem),
  provenance: z.record(z.string()),
});

export const Report = z.object({
  schema_version: z.literal("report/3"),
  run_id: z.string(),
  name: z.string(),
  mode: Mode,
  building_type: z.string(),
  input_quality: z.object({
    level: z.enum(["high", "medium", "low"]), provided: z.array(z.string()), defaulted: z.array(z.string()),
    geometry: z.string(), measure_first: z.array(z.string()), note: z.string(),
  }),
  climate: Climate,
  recommendation: z.object({
    package_id: z.string().nullable(), priority: z.string(), budget_bdt: num.nullable(), feasible_count: num,
    rationale: z.array(z.object({ text: z.string(), field_path: z.string().nullable() })),
  }),
  caveats: z.array(z.object({ intervention: z.string(), rule: z.string(), text: z.string(), evidence: z.string().nullable() })),
  detail_basis: z.string(),
  compute_seconds: num.optional(),
  engine_versions: z.record(z.string()),
  catalog_version: z.string(),
  input: z.record(z.union([z.string(), num, z.null()])),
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
  schema_version: z.literal("viz/3"),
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
    units: z.record(z.string()),
    step_hours: num,
    start_doy: num,
    start_hour: num,
    hours: num,
    hour: z.array(num),
    t_out: z.array(num),
    rh: z.array(num),
    wind_speed: z.array(num),
    wind_dir: z.array(num),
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
  context: z.object({ mode: Mode, building_type: z.string(), scenario: z.string(), priority: z.string(), budget_bdt: num.nullable() }),
  building_types: z.record(num),
  image: z.string(),
  scale_px_per_m: num,
  origin_px: Pt,
  input_defaults: z.record(num),
});

export const Answer = z.object({
  question: z.string(), intent: z.string().nullable(), text: z.string(),
  claims: z.array(z.object({ value: num, field_path: z.string() })), engine: z.string(), validated: z.boolean(),
  fallback_reason: z.string().optional(), run_id: z.string(),
});
const Suggested = z.object({ run_id: z.string(), intents: z.record(z.array(z.string())), answers: z.array(Answer) });
export const ClimateFile = z.object({
  summary: Climate,
  daily: z.object({ t_max: z.array(num), t_min: z.array(num), rh_max: z.array(num), rh_min: z.array(num) }),
});
const Job = z.object({
  job_id: z.string(), status: z.enum(["queued", "running", "done", "failed"]), stage: z.string().nullable(),
  progress: num, run_id: z.string().nullable(), error: z.string().nullable(),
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
export type Answer = z.infer<typeof Answer>;
export type Climate = z.infer<typeof Climate>;
export type ClimateFile = z.infer<typeof ClimateFile>;
export type Job = z.infer<typeof Job>;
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

  climate: (scenario: string) => get(url(`/demo-data/climate/${encodeURIComponent(scenario)}.json`, `/api/v1/climate?scenario=${encodeURIComponent(scenario)}`), ClimateFile),
  suggested: async (id: string) => get(url(`/demo-data/assistant/${checkId(id)}.json`, `/api/v1/runs/${id}/assistant`), Suggested),

  /** Live: the backend answers with tools (optionally Gemini). Demo: Gemini phrases from the precomputed grounded answers
   *  (server route, validated); if it is not configured or fails validation, the closest precomputed answer is used. */
  ask: async (id: string, question: string): Promise<Answer> => {
    if (DEMO_MODE) {
      const llm = await fetch("/api/assistant", {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ run_id: checkId(id), question }),
      }).then((r) => (r.ok ? r.json() : null), () => null);
      const parsed = llm && Answer.safeParse(llm);
      if (parsed?.success) return parsed.data;
      const s = await api.suggested(id);
      const q = question.toLowerCase();
      const scored = Object.entries(s.intents).map(([intent, words]) => [intent, words.filter((w) => q.includes(w)).length] as const);
      const [intent, hits] = scored.reduce((a, b) => (b[1] > a[1] ? b : a), ["", 0] as readonly [string, number]);
      const hit = hits > 0 ? s.answers.find((a) => a.intent === intent) : undefined;
      return hit ? { ...hit, question } : {
        question, intent: null, run_id: id, engine: "demo", validated: true, claims: [],
        text: "In demo mode I answer from precomputed, tool-grounded answers about this run: why a package was recommended, where the heat comes from, the budget, uncertainty, climate, next steps and limitations. Try one of the suggested questions.",
      };
    }
    const res = await fetch(`${API_BASE}/api/v1/runs/${checkId(id)}/assistant`, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question }),
    });
    return parse(res, Answer);
  },

  startJob: async (input: Record<string, unknown>) => {
    if (DEMO_MODE) throw new Error("Demo mode cannot run new analyses");
    const res = await fetch(`${API_BASE}/api/v1/jobs`, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(input),
    });
    return parse(res, Job);
  },
  job: (jobId: string) => fetch(`${API_BASE}/api/v1/jobs/${encodeURIComponent(jobId)}`).then((r) => parse(r, Job)),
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
