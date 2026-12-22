"use client";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useRef, useState, type DragEvent } from "react";
import { ContextForm, type Context } from "@/components/analyze/ContextForm";
import { PlanEditor, type Selection, type Tool } from "@/components/analyze/PlanEditor";
import { BuildingViewer, type ModelInput } from "@/components/three/BuildingViewer";
import { Stepper, type StepState } from "@/components/ui/interactive";
import { Badge, Button, Card, ErrorState, IllustrativeBadge, PageHeader, Skeleton } from "@/components/ui/primitives";
import { api, DEMO_MODE, useData, type Confirmation, type SamplePlan } from "@/lib/api";
import { analyse, toWorld, type Proposal } from "@/lib/geometry";
import { IMPORTERS, PLANNED_IMPORTERS } from "@/lib/importers";
import { suggestOutline } from "@/lib/autotrace";
import { EMPTY_TRACE, fitOpening, edgeLengthM, fromProposal, gridPaper, pruneOpenings, rectanglePlan, sameJson, scaleFrom, toProposal, type Calibration, type Px, type TraceState } from "@/lib/trace";
import { num } from "@/lib/format";

const STEPS = [
  { id: "upload", label: "Upload plan" },
  { id: "scale", label: "Scale and north" },
  { id: "trace", label: "Trace building" },
  { id: "confirm", label: "Confirm geometry" },
  { id: "context", label: "Context" },
  { id: "review", label: "Review and run" },
] as const;
type StepId = (typeof STEPS)[number]["id"];
const STAGES = ["Climate and site", "Geometry", "Thermal physics", "Optimization", "Uncertainty and report"];
const ENGINE_STAGES = ["climate", "geometry", "thermal", "optimization", "uncertainty"];
const DRAFT_KEY = "tensor:analyze-draft";
const DIM_PX = 30; // grid paper scale for plans entered as dimensions
const ENGINE_FIELDS = ["wall_u", "roof_u", "roof_absorptance", "wall_absorptance", "thermal_mass_kj_m2k", "window_u", "window_shgc",
  "window_shading_factor", "window_open_fraction", "ach_open", "ach_infiltration", "internal_gains_w_m2", "cooling_setpoint_c", "cooling_cop"];

type Underlay = { url: string; w: number; h: number; kind: "sample" | "upload" | "dimensions"; name: string; sha256?: string };
type Dims = { width: number; depth: number; floors: number; floorHeight: number; north: number; wwr: Record<"N" | "E" | "S" | "W", number> };

function readDraft() {
  try {
    const raw = localStorage.getItem(DRAFT_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null; // storage blocked or corrupt: start fresh
  }
}

function imagePixels(url: string, maxW = 900) {
  return new Promise<{ data: ImageData; scale: number }>((resolve, reject) => {
    const img = new Image();
    img.onload = () => {
      const scale = Math.min(1, maxW / (img.naturalWidth || maxW));
      const c = document.createElement("canvas");
      c.width = Math.max(1, Math.round(img.naturalWidth * scale));
      c.height = Math.max(1, Math.round(img.naturalHeight * scale));
      const g = c.getContext("2d");
      if (!g) return reject(new Error("Canvas unavailable"));
      g.drawImage(img, 0, 0, c.width, c.height);
      resolve({ data: g.getImageData(0, 0, c.width, c.height), scale });
    };
    img.onerror = () => reject(new Error("The image could not be read."));
    img.src = url;
  });
}

function loadImage(url: string) {
  return new Promise<{ w: number; h: number }>((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve({ w: img.naturalWidth || 1200, h: img.naturalHeight || 900 });
    img.onerror = () => reject(new Error("The image could not be read."));
    img.src = url;
  });
}

async function sha256Hex(file: File) {
  const d = await crypto.subtle.digest("SHA-256", await file.arrayBuffer());
  return Array.from(new Uint8Array(d), (b) => b.toString(16).padStart(2, "0")).join("");
}

function DimensionsForm({ onCreate }: { onCreate: (d: Dims) => void }) {
  const [d, setD] = useState<Dims>({ width: 10, depth: 12, floors: 3, floorHeight: 3, north: 0, wwr: { N: 0.2, E: 0.15, S: 0.2, W: 0.15 } });
  const field = (label: string, key: "width" | "depth" | "floors" | "floorHeight" | "north", min: number, max: number, step: number) => (
    <label key={key} className="flex flex-col gap-1 text-sm">{label}
      <input type="number" min={min} max={max} step={step} value={d[key]} onChange={(e) => setD({ ...d, [key]: Number(e.target.value) })}
        className="w-28 border border-concrete-400 bg-paper px-2 py-1 font-mono" />
    </label>
  );
  const valid = d.width >= 3 && d.width <= 60 && d.depth >= 3 && d.depth <= 60 && d.floors >= 1 && d.floors <= 10 && d.floorHeight >= 2.4 && d.floorHeight <= 5;
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap gap-4">
        {field("Width, east–west (m)", "width", 3, 60, 0.5)}
        {field("Depth, north–south (m)", "depth", 3, 60, 0.5)}
        {field("Floors", "floors", 1, 10, 1)}
        {field("Floor height (m)", "floorHeight", 2.4, 5, 0.1)}
        {field("North, ° clockwise from plan top", "north", 0, 359, 5)}
      </div>
      <fieldset className="flex flex-wrap gap-4 text-sm">
        <legend className="mb-1">Window-to-wall ratio per facade (0–0.8)</legend>
        {(["N", "E", "S", "W"] as const).map((f) => (
          <label key={f} className="flex items-center gap-1">{f}
            <input type="number" min={0} max={0.8} step={0.05} value={d.wwr[f]} onChange={(e) => setD({ ...d, wwr: { ...d.wwr, [f]: Number(e.target.value) } })}
              className="w-20 border border-concrete-400 bg-paper px-2 py-1 font-mono" />
          </label>
        ))}
      </fieldset>
      <div><Button variant="primary" disabled={!valid} onClick={() => onCreate(d)}>Create plan</Button></div>
      <p className="text-xs text-ink-2">Creates a rectangular plan on grid paper with windows in bays matching these ratios. You can still edit it before confirming.</p>
    </div>
  );
}

export default function AnalyzePage() {
  const sample = useData("sample-plan", api.samplePlan);
  return sample.error ? <ErrorState message={sample.error} /> : sample.data ? <Analyze sample={sample.data} /> : <Skeleton className="h-96" label="Preparing the analysis workspace" />;
}

function Analyze({ sample }: { sample: SamplePlan }) {
  const router = useRouter();
  const baseDefaults = sample.input_defaults;
  const [step, setStep] = useState<StepId>("upload");
  const [image, setImage] = useState<Underlay | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [scalePts, setScalePts] = useState<Px[]>([]);
  const [scaleMetres, setScaleMetres] = useState("");
  const [pxPerM, setPxPerM] = useState<number | null>(null);
  const [originPx, setOriginPx] = useState<Px>([0, 0]);
  const [north, setNorth] = useState(0);
  const [floors, setFloors] = useState(2);
  const [floorHeight, setFloorHeight] = useState(3);
  const [trace, setTraceState] = useState<TraceState>(EMPTY_TRACE);
  const [past, setPast] = useState<TraceState[]>([]);
  const [future, setFuture] = useState<TraceState[]>([]);
  const [tool, setTool] = useState<Tool>("outline");
  const [selection, setSelection] = useState<Selection>(null);
  const [snap, setSnap] = useState(true);
  const [zoom, setZoom] = useState(1);
  const [confirmed, setConfirmed] = useState<{ key: string; c: Confirmation } | null>(null);
  const [confirmError, setConfirmError] = useState<string | null>(null);
  const [ctx, setCtx] = useState<Context>(() => ({
    name: "My building", mode: "free_running", buildingType: "house", scenario: "typical_hot_season", priority: "balanced", budget: null,
    values: Object.fromEntries(ENGINE_FIELDS.map((k) => [k, k === "internal_gains_w_m2" ? sample.building_types.house : baseDefaults[k]])),
  }));
  const [stage, setStage] = useState(-1);
  const [progress, setProgress] = useState(0);
  const [runError, setRunError] = useState<string | null>(null);
  const [suggestNote, setSuggestNote] = useState<string | null>(null);
  const [draft, setDraft] = useState<{ savedAt: string; kind: string } | null>(null);
  const keepTraceOnUpload = useRef(false);
  const defaults: Record<string, number> = useMemo(() => ({ ...baseDefaults, internal_gains_w_m2: sample.building_types[ctx.buildingType] }), [baseDefaults, sample, ctx.buildingType]);

  // drafts: offer to resume once, then autosave as the user works (uploaded images are not stored, only their tracing)
  useEffect(() => {
    const d = readDraft();
    if (d?.savedAt) setDraft({ savedAt: d.savedAt, kind: d.image?.kind ?? "none" });
  }, []);
  useEffect(() => {
    if (!image && !trace.outline.length) return;
    try {
      localStorage.setItem(DRAFT_KEY, JSON.stringify({
        savedAt: new Date().toISOString(), step, ctx, trace, pxPerM, originPx, north, floors, floorHeight, scalePts, scaleMetres,
        image: image && (image.kind === "upload" ? { kind: "upload", name: image.name } : image),
      }));
    } catch { /* storage full or blocked: drafts are a convenience only */ }
  }, [step, ctx, trace, pxPerM, originPx, north, floors, floorHeight, scalePts, scaleMetres, image]);

  const resumeDraft = () => {
    const d = readDraft();
    setDraft(null);
    if (!d) return;
    setCtx(d.ctx); setTraceState(d.trace); setPxPerM(d.pxPerM); setOriginPx(d.originPx); setNorth(d.north);
    setFloors(d.floors); setFloorHeight(d.floorHeight); setScalePts(d.scalePts ?? []); setScaleMetres(d.scaleMetres ?? "");
    if (d.image?.kind === "upload") {
      keepTraceOnUpload.current = true;
      setStep("upload");
      setUploadError(`Draft restored. Choose ${d.image.name} again to continue; your tracing and scale are kept.`);
    } else if (d.image) {
      setImage(d.image);
      setStep(d.step === "review" ? "context" : d.step);
    }
  };
  const discardDraft = () => {
    try { localStorage.removeItem(DRAFT_KEY); } catch { /* ignore */ }
    setDraft(null);
  };

  const calib: Calibration | null = pxPerM ? { pxPerM, originPx, northDeg: north, floors, floorHeight } : null;
  const source = useMemo(() => (image?.kind === "sample" ? sample.proposal.source : { kind: "upload", scale_px_per_m: pxPerM ? Math.round(pxPerM * 1000) / 1000 : undefined, file_sha256: image?.sha256 }), [image, pxPerM, sample]);
  const proposal: Proposal | null = calib ? toProposal(trace, calib, source) : null;
  const analysis = proposal && trace.outline.length >= 3 ? analyse(proposal) : null;
  const key = proposal ? JSON.stringify(proposal) : "";
  const isConfirmed = confirmed?.key === key && Boolean(key);

  // history: every committed edit is undoable; drags push one snapshot at drag start
  const setTrace = useCallback((next: TraceState, transient = false) => {
    if (!transient) { setPast((p) => [...p.slice(-80), trace]); setFuture([]); }
    setTraceState(pruneOpenings(next));
  }, [trace]);
  const undo = () => { const prev = past.at(-1); if (!prev) return; setPast(past.slice(0, -1)); setFuture([trace, ...future]); setTraceState(prev); };
  const redo = () => { const nxt = future[0]; if (!nxt) return; setFuture(future.slice(1)); setPast([...past, trace]); setTraceState(nxt); };

  const removeSelection = useCallback(() => {
    const s = selection;
    if (!s) return;
    if (s.kind === "room") setTrace({ ...trace, rooms: trace.rooms.filter((_, i) => i !== s.index) });
    else if (s.kind !== "vertex") {
      const kind = s.kind === "window" ? "windows" : "doors";
      setTrace({ ...trace, [kind]: trace[kind].filter((_, i) => i !== s.index) });
    } else if (s.target === "outline") {
      if (trace.outline.length > 3) {
        const n = trace.outline.length, gone = new Set([s.index, (s.index - 1 + n) % n]);
        const keep = <T extends { edge: number }>(o: T) => !gone.has(o.edge);
        const shift = <T extends { edge: number }>(o: T) => ({ ...o, edge: o.edge > s.index ? o.edge - 1 : o.edge });
        setTrace({ ...trace, outline: trace.outline.filter((_, i) => i !== s.index), windows: trace.windows.filter(keep).map(shift), doors: trace.doors.filter(keep).map(shift) });
      }
    } else {
      const ri = s.target;
      const r = trace.rooms[ri];
      if (r && r.polygon.length > 3) setTrace({ ...trace, rooms: trace.rooms.map((x, i) => (i === ri ? { ...x, polygon: x.polygon.filter((_, j) => j !== s.index) } : x)) });
    }
    setSelection(null);
  }, [selection, trace, setTrace]);

  useEffect(() => {
    if (step !== "trace") return;
    const onKey = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement).closest("input, textarea, select")) return;
      const mod = e.ctrlKey || e.metaKey;
      if (mod && e.key.toLowerCase() === "z") { e.preventDefault(); if (e.shiftKey) redo(); else undo(); }
      else if (mod && e.key.toLowerCase() === "y") { e.preventDefault(); redo(); }
      else if (e.key === "Delete" || e.key === "Backspace") removeSelection();
      else if (e.key === "Enter" && !trace.closed && trace.outline.length >= 3) setTrace({ ...trace, closed: true });
      else if (e.key === "Escape") setSelection(null);
      else if (!mod && "vorwd".includes(e.key.toLowerCase()) && e.key.length === 1) {
        setTool(({ v: "select", o: "outline", r: "room", w: "window", d: "door" } as const)[e.key.toLowerCase() as "v"]);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  const loadSample = async () => {
    setBusy(true);
    try {
      const { w, h } = await loadImage(sample.image);
      const c: Calibration = { pxPerM: sample.scale_px_per_m, originPx: sample.origin_px, northDeg: sample.proposal.north_deg, floors: sample.proposal.floors, floorHeight: sample.proposal.floor_height_m };
      setImage({ url: sample.image, w, h, kind: "sample", name: "Sample apartment plan (procedural drawing)" });
      setPxPerM(c.pxPerM); setOriginPx(c.originPx); setNorth(c.northDeg); setFloors(c.floors); setFloorHeight(c.floorHeight);
      setScalePts([[sample.origin_px[0], h - 40], [sample.origin_px[0] + 5 * sample.scale_px_per_m, h - 40]]); setScaleMetres("5");
      setTraceState(fromProposal(sample.proposal, c)); setPast([]); setFuture([]);
      setCtx((x) => ({
        ...x, name: sample.name, mode: sample.context.mode, buildingType: sample.context.building_type, scenario: sample.context.scenario,
        priority: sample.context.priority as Context["priority"], budget: sample.context.budget_bdt,
        values: { ...x.values, internal_gains_w_m2: sample.building_types[sample.context.building_type] },
      }));
      setUploadError(null);
      setTool("select");
      setStep("trace");
    } catch (e) {
      setUploadError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  // one-click entry from the landing page and the command palette: /analyze?sample=1
  useEffect(() => {
    if (new URLSearchParams(window.location.search).get("sample") === "1") loadSample();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- run once on mount
  }, []);

  const onFile = async (file: File | undefined) => {
    if (!file) return;
    setBusy(true);
    setUploadError(null);
    try {
      const v = await api.validateUpload(file);
      if (v.content_type === "application/pdf") throw new Error("The PDF is valid, but this version can only show PNG, JPEG or WebP as a tracing underlay. Export the plan page as an image and upload that.");
      const url = URL.createObjectURL(file);
      const { w, h } = await loadImage(url);
      setImage({ url, w, h, kind: "upload", name: file.name, sha256: await sha256Hex(file) });
      if (keepTraceOnUpload.current) {
        keepTraceOnUpload.current = false;
        setUploadError(null);
        setStep("trace");
        return;
      }
      setPxPerM(null); setScalePts([]); setScaleMetres(""); setOriginPx([0, 0]); setNorth(0);
      setTraceState(EMPTY_TRACE); setPast([]); setFuture([]); setTool("outline");
      setStep("scale");
    } catch (e) {
      setUploadError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const createFromDims = (d: Dims) => {
    const plan = rectanglePlan(d.width, d.depth, d.floorHeight, d.wwr);
    const c: Calibration = { pxPerM: DIM_PX, originPx: [60, 60], northDeg: d.north, floors: d.floors, floorHeight: d.floorHeight };
    const w = Math.round(d.width * DIM_PX + 120), h = Math.round(d.depth * DIM_PX + 120);
    setImage({ url: gridPaper(w, h, DIM_PX), w, h, kind: "dimensions", name: `Grid plan ${d.width} × ${d.depth} m` });
    setPxPerM(DIM_PX); setOriginPx([60, 60]); setNorth(d.north); setFloors(d.floors); setFloorHeight(d.floorHeight);
    setTraceState(fromProposal({ schema_version: "geometry-proposal/1", units: "m", north_deg: d.north, floors: d.floors,
      floor_height_m: d.floorHeight, outline: plan.outline, rooms: [], windows: plan.windows, doors: [] }, c));
    setPast([]); setFuture([]); setTool("select"); setUploadError(null);
    setStep("confirm");
  };

  const suggest = async () => {
    if (!image) return;
    setSuggestNote(null);
    try {
      const { data, scale } = await imagePixels(image.url);
      const s = suggestOutline(data);
      if (!s) return setSuggestNote("No clear outer walls found. Trace the outline by hand.");
      setTrace({ ...trace, outline: s.outline.map(([x, y]) => [x / scale, y / scale] as Px), closed: true, windows: [], doors: [] });
      setTool("select");
      setSuggestNote(`Suggested a rectangular outline (confidence ${Math.round(s.confidence * 100)}%). Check the corners and drag them to fit; add windows next.`);
    } catch (e) {
      setSuggestNote(e instanceof Error ? e.message : String(e));
    }
  };

  const applyScale = () => {
    const k = scalePts.length === 2 ? scaleFrom(scalePts[0], scalePts[1], Number(scaleMetres)) : null;
    if (k) setPxPerM(k);
  };

  const confirm = async () => {
    if (!proposal) return;
    setConfirmError(null);
    try {
      setConfirmed({ key, c: await api.confirmGeometry(proposal) });
    } catch (e) {
      setConfirmError(e instanceof Error ? e.message : String(e));
    }
  };

  const reducedMotion = typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const sc = sample.context;
  const exactSample = proposal !== null && sameJson(proposal, sample.proposal) && ctx.mode === sc.mode && ctx.buildingType === sc.building_type
    && ctx.scenario === sc.scenario && ctx.priority === sc.priority && ctx.budget === sc.budget_bdt && ENGINE_FIELDS.every((k) => ctx.values[k] === defaults[k]);
  const run = async () => {
    if (!proposal || !isConfirmed || !confirmed) return;
    setRunError(null);
    const budget = ctx.budget ? `budget=${ctx.budget}` : "";
    if (DEMO_MODE) {
      for (let i = 0; i < STAGES.length; i++) { setStage(i); await new Promise((r) => setTimeout(r, reducedMotion ? 0 : 450)); }
      setStage(STAGES.length);
      discardDraft();
      router.push(`/runs/${sample.run_id}?replay=${exactSample ? "exact" : "substitute"}${budget && `&${budget}`}`);
      return;
    }
    setStage(0);
    try {
      // send only what the user changed, so the run's input-quality indicator reflects real information
      const values = Object.fromEntries(Object.entries(ctx.values).filter(([k, v]) => v !== defaults[k] && (ctx.mode === "conditioned" || !k.startsWith("cooling"))));
      let job = await api.startJob({
        name: ctx.name || "Untitled building", mode: ctx.mode, building_type: ctx.buildingType, scenario: ctx.scenario, priority: ctx.priority,
        ...(ctx.budget ? { budget_bdt: ctx.budget } : {}), geometry: proposal, geometry_confirmed_sha256: confirmed.c.geometry_sha256, ...values,
      });
      while (job.status === "queued" || job.status === "running") {
        await new Promise((r) => setTimeout(r, 600));
        job = await api.job(job.job_id);
        setStage(Math.max(0, ENGINE_STAGES.indexOf(job.stage ?? "climate")));
        setProgress(job.progress);
      }
      if (job.status === "failed" || !job.run_id) throw new Error(job.error ?? "The analysis failed.");
      setStage(STAGES.length);
      discardDraft();
      router.push(`/runs/${job.run_id}`);
    } catch (e) {
      setStage(-1);
      setRunError(e instanceof Error ? e.message : String(e));
    }
  };

  // step gating
  const done: Record<StepId, boolean> = {
    upload: Boolean(image), scale: Boolean(pxPerM), trace: Boolean(analysis?.ok && trace.closed),
    confirm: isConfirmed, context: isConfirmed, review: false,
  };
  const order = STEPS.map((s) => s.id);
  const reachable = (id: StepId) => order.slice(0, order.indexOf(id)).every((s) => done[s]);
  const stepState = (id: StepId): StepState => (id === step ? "current" : done[id] && reachable(id) ? "complete" : reachable(id) ? "upcoming" : "blocked");
  const next = () => { const i = order.indexOf(step); if (done[step] && i < order.length - 1) setStep(order[i + 1]); };

  const liveModel: ModelInput | null = useMemo(() => {
    if (!analysis || !proposal || !trace.closed || !analysis.edges.length || analysis.areaM2 < 1) return null;
    return {
      id: "draft", interventions: [], overlay: null,
      geometry: {
        footprint: analysis.world, floors: proposal.floors, floor_height_m: proposal.floor_height_m,
        facades: analysis.edges.map((e) => ({ edge: e.edge, facade: e.facade, length_m: e.length_m })),
        windows: proposal.windows, wwr: analysis.wwr,
        rooms: proposal.rooms.map((r) => ({ name: r.name, polygon: toWorld(r.polygon, proposal.north_deg) })),
      },
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- key captures the proposal
  }, [key, trace.closed]);

  const sel = selection;
  const selectedOpening = sel && (sel.kind === "window" || sel.kind === "door") ? (sel.kind === "window" ? trace.windows : trace.doors)[sel.index] : null;
  const updateOpening = (patch: Record<string, number>) => {
    if (!sel || (sel.kind !== "window" && sel.kind !== "door") || !selectedOpening || !calib) return;
    const L = edgeLengthM(trace, calib, selectedOpening.edge);
    const merged = { ...selectedOpening, ...patch };
    const fit = fitOpening(L, merged.offset_m, merged.width_m);
    const o = { ...merged, ...fit };
    setTrace(sel.kind === "window"
      ? { ...trace, windows: trace.windows.map((w, i) => (i === sel.index ? o : w)) }
      : { ...trace, doors: trace.doors.map((d, i) => (i === sel.index ? o : d)) });
  };

  const geometryBadge = isConfirmed
    ? <Badge tone="passed">■ Geometry confirmed{confirmed?.c.local ? " (demo: checked locally)" : ""}</Badge>
    : <Badge tone="partial">◩ Geometry unconfirmed</Badge>;

  const viewer = (h = "h-[300px]") => liveModel ? (
    <BuildingViewer className={h} label="Live extrusion of your traced plan" models={[liveModel]}
      caption={<>Schematic massing from your inputs · not an as-built model · {isConfirmed ? "confirmed" : "unconfirmed"}</>} />
  ) : (
    <div className={`blueprint flex ${h} items-center justify-center border border-dashed border-concrete-400 p-4 text-center text-sm text-ink-2`}>
      The 3D extrusion appears when the outline is closed and the scale is set.
    </div>
  );

  return (
    <div className="flex flex-col gap-5">
      <PageHeader eyebrow="Analyze" title="From a plan to findings" actions={geometryBadge}>
        Upload a floor plan or enter dimensions, trace or adjust the outline and openings, confirm the geometry, then run. Outline suggestions from images are assisted reading: you check and confirm them.
      </PageHeader>
      {DEMO_MODE && (
        <p className="border-l-4 border-steel bg-paper-2 p-3 text-sm">
          <strong>Demo mode: precomputed.</strong> Tracing and confirmation work here, but no new simulation runs without the backend. The last step replays a stored run and says whether it matches your inputs.
        </p>
      )}
      {draft && (
        <div role="status" className="flex flex-wrap items-center justify-between gap-3 border border-accent bg-accent-soft p-3 text-sm">
          <span><strong>Unfinished analysis found</strong> (saved {new Date(draft.savedAt).toLocaleString()}).</span>
          <span className="flex gap-2">
            <Button size="sm" variant="primary" onClick={resumeDraft}>Resume</Button>
            <Button size="sm" onClick={discardDraft}>Start over</Button>
          </span>
        </div>
      )}
      <div className="flex flex-col gap-5">
        <nav aria-label="Analysis steps"><Stepper horizontal steps={STEPS.map((s) => ({ id: s.id, label: s.label, state: stepState(s.id) }))} onSelect={(id) => reachable(id as StepId) && setStep(id as StepId)} /></nav>

        <section aria-label={STEPS.find((s) => s.id === step)?.label} className="min-w-0">
          {step === "upload" && (
            <div className="flex flex-col gap-4">
              <label onDragOver={(e: DragEvent) => e.preventDefault()} onDrop={(e: DragEvent) => { e.preventDefault(); onFile(e.dataTransfer.files[0]); }}
                className="blueprint flex min-h-64 cursor-pointer flex-col items-center justify-center gap-3 border-2 border-dashed border-concrete-400 p-8 text-center hover:border-accent focus-within:border-accent">
                <span className="font-display text-lg font-semibold">Drop a floor plan here, or choose a file</span>
                <span className="text-sm text-ink-2">PNG, JPEG or WebP up to 10 MB. The file is checked by its content{DEMO_MODE ? " in your browser and never leaves it" : " by the backend and not stored"}.</span>
                <input type="file" accept="image/png,image/jpeg,image/webp,application/pdf" className="sr-only" onChange={(e) => onFile(e.target.files?.[0])} />
                <span className="border border-ink px-4 py-2 text-sm">Choose file</span>
              </label>
              <div className="flex flex-wrap items-center gap-3">
                <Button variant="accent" onClick={loadSample} disabled={busy}>Use the sample building</Button>
                <span className="text-sm text-ink-2">A five-storey apartment floor drawn procedurally, already scaled and traced.</span>
              </div>
              <details className="border border-concrete-200 p-4">
                <summary className="cursor-pointer font-display font-semibold">No drawing? Enter dimensions instead</summary>
                <div className="mt-3"><DimensionsForm onCreate={createFromDims} /></div>
              </details>
              {busy && <Skeleton className="h-12" label="Checking file" />}
              {uploadError && <ErrorState message={uploadError} offline={false} />}
              <p className="text-xs text-ink-2">
                Not available yet: {PLANNED_IMPORTERS.join(", ")}{IMPORTERS.length ? "" : " (extension point documented in src/lib/importers.ts)"}.
              </p>
            </div>
          )}

          {step !== "upload" && image && (step === "scale" || step === "trace") && (
            <div className="grid gap-4 lg:grid-cols-[3fr_2fr]">
              <div className="flex min-w-0 flex-col gap-2">
                <PlanEditor image={image} mode={step === "scale" ? "scale" : "trace"} trace={trace} calib={calib} tool={tool}
                  selection={selection} snap={snap} zoom={zoom} scalePts={scalePts} onScalePts={setScalePts}
                  onChange={setTrace} onDragStart={() => { setPast((p) => [...p, trace]); setFuture([]); }} onSelect={setSelection} />
                <div className="flex flex-wrap items-center gap-2 font-mono text-xs text-ink-2">
                  <span>{image.name}</span>
                  <Button size="sm" onClick={() => setZoom((z) => Math.max(0.5, z / 1.25))} aria-label="Zoom out">−</Button>
                  <span>{Math.round(zoom * 100)}%</span>
                  <Button size="sm" onClick={() => setZoom((z) => Math.min(3, z * 1.25))} aria-label="Zoom in">+</Button>
                </div>
              </div>

              <div className="flex flex-col gap-4">
                {step === "scale" ? (
                  <Card eyebrow="Step 2" title="Scale and north">
                    <ol className="list-inside list-decimal space-y-1 text-sm text-ink-2">
                      <li>Click two points on the plan whose real distance you know (a dimension line or a long wall).</li>
                      <li>Enter that distance and apply.</li>
                      <li>Set where north points, measured clockwise from the top of the image.</li>
                    </ol>
                    <div className="mt-3 flex flex-wrap items-end gap-2">
                      <label className="flex flex-col gap-1 text-sm">Distance between points (m)
                        <input type="number" min={0.5} step={0.1} value={scaleMetres} onChange={(e) => setScaleMetres(e.target.value)}
                          className="w-28 border border-concrete-400 bg-paper px-2 py-1 font-mono" />
                      </label>
                      <Button variant="primary" onClick={applyScale} disabled={scalePts.length !== 2 || !(Number(scaleMetres) > 0)}>Apply scale</Button>
                    </div>
                    <p className="mt-2 font-mono text-xs">{scalePts.length}/2 points · {pxPerM ? `${num(pxPerM, 2)} px per metre` : "scale not set"}</p>
                    <label className="mt-4 flex flex-col gap-1 text-sm">North: {north}° clockwise from image top
                      <input type="range" min={0} max={359} value={north} onChange={(e) => setNorth(Number(e.target.value))} className="accent-[var(--color-accent)]" aria-label="North direction in degrees" />
                    </label>
                  </Card>
                ) : (
                  <Card eyebrow="Step 3" title="Trace the building">
                    <div className="flex flex-wrap gap-1" role="toolbar" aria-label="Tracing tools">
                      {([["select", "Select / edit", "V"], ["outline", "Outline", "O"], ["room", "Room", "R"], ["window", "Window", "W"], ["door", "Door", "D"]] as const).map(([t, label, kbd]) => (
                        <Button key={t} size="sm" variant={tool === t ? "primary" : "secondary"} aria-pressed={tool === t} onClick={() => setTool(t)} title={`Shortcut ${kbd}`}>{label}</Button>
                      ))}
                    </div>
                    <div className="mt-2 flex flex-wrap gap-1">
                      <Button size="sm" variant="ghost" onClick={undo} disabled={!past.length}>Undo</Button>
                      <Button size="sm" variant="ghost" onClick={redo} disabled={!future.length}>Redo</Button>
                      <Button size="sm" variant="ghost" onClick={removeSelection} disabled={!selection}>Delete</Button>
                      <Button size="sm" variant="ghost" onClick={() => setTrace({ ...trace, outline: [], closed: false, windows: [], doors: [] })} disabled={!trace.outline.length}>Clear outline</Button>
                      {image.kind !== "dimensions" && <Button size="sm" variant="secondary" onClick={suggest}>Suggest outline from image</Button>}
                      <label className="flex items-center gap-1 text-xs"><input type="checkbox" checked={snap} onChange={(e) => setSnap(e.target.checked)} /> Snap</label>
                    </div>
                    <p className="mt-2 text-xs text-ink-2">
                      {tool === "outline" ? (trace.closed ? "Outline closed. Use Select to drag corners, or Clear to redraw." : "Click each outer corner. Click the first corner or press Enter to close.")
                        : tool === "room" ? "Click room corners; click the first corner to close. Rooms are labels for the plan: the engine is single-zone."
                        : tool === "window" ? "Click on an outline wall to add a window; edit its size below. Windows repeat on every floor."
                        : tool === "door" ? "Click on an outline wall to add a door (informational)."
                        : "Drag corners to edit. Click a window, door or room to select it. Delete removes it. Ctrl+Z undoes."}
                    </p>
                    {suggestNote && <p role="status" className="mt-2 border-l-2 border-steel pl-2 text-xs">{suggestNote}</p>}
                    <div className="mt-3 grid grid-cols-2 gap-3">
                      <label className="flex flex-col gap-1 text-sm">Floors
                        <input type="number" min={1} max={10} value={floors} onChange={(e) => setFloors(Math.max(1, Math.min(10, Math.round(Number(e.target.value)) || 1)))} className="border border-concrete-400 bg-paper px-2 py-1 font-mono" />
                      </label>
                      <label className="flex flex-col gap-1 text-sm">Floor height (m)
                        <input type="number" min={2.4} max={5} step={0.1} value={floorHeight} onChange={(e) => setFloorHeight(Number(e.target.value))} className="border border-concrete-400 bg-paper px-2 py-1 font-mono" />
                      </label>
                    </div>
                    {selectedOpening && sel && (sel.kind === "window" || sel.kind === "door") && (
                      <fieldset className="mt-3 grid grid-cols-2 gap-2 border-t border-concrete-200 pt-3 text-sm">
                        <legend className="font-mono text-xs uppercase text-accent">{sel.kind} {sel.index + 1} · wall {selectedOpening.edge + 1}</legend>
                        {(["width_m", "offset_m", ...(sel.kind === "window" ? ["height_m", "sill_m"] : [])] as const).map((f) => (
                          <label key={f} className="flex flex-col gap-1">{f.replace("_m", "").replace("offset", "centre from corner")} (m)
                            <input type="number" step={0.05} value={(selectedOpening as unknown as Record<string, number>)[f] ?? ""} onChange={(e) => updateOpening({ [f]: Number(e.target.value) })}
                              className="border border-concrete-400 bg-paper px-2 py-1 font-mono" />
                          </label>
                        ))}
                      </fieldset>
                    )}
                    {sel?.kind === "room" && trace.rooms[sel.index] && (
                      <label className="mt-3 flex flex-col gap-1 border-t border-concrete-200 pt-3 text-sm">Room name
                        <input value={trace.rooms[sel.index].name} maxLength={40}
                          onChange={(e) => setTrace({ ...trace, rooms: trace.rooms.map((r, i) => (i === sel.index ? { ...r, name: e.target.value || "Room" } : r)) })}
                          className="border border-concrete-400 bg-paper px-2 py-1" />
                      </label>
                    )}
                  </Card>
                )}
                {analysis && analysis.errors.length > 0 && trace.closed && (
                  <div role="status" className="border-l-4 border-partial bg-paper-2 p-3 text-sm">
                    <p className="font-semibold text-partial">Fix before confirming</p>
                    <ul className="mt-1 list-inside list-disc">{analysis.errors.map((e) => <li key={e}>{e}</li>)}</ul>
                  </div>
                )}
                {step === "trace" && viewer()}
              </div>
            </div>
          )}

          {step === "confirm" && analysis && proposal && (
            <div className="grid gap-4 lg:grid-cols-[2fr_3fr]">
              <Card eyebrow="Step 4" title="Confirm geometry" actions={geometryBadge}>
                <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 font-mono text-xs">
                  <dt className="text-concrete-600">footprint</dt><dd>{num(analysis.areaM2, 1)} m² · {proposal.floors} floors × {proposal.floor_height_m} m</dd>
                  <dt className="text-concrete-600">engine rectangle</dt><dd>{num(analysis.equivalentRect[0], 2)} × {num(analysis.equivalentRect[1], 2)} m ({num((analysis.equivalentRect[0] * analysis.equivalentRect[1]) / analysis.areaM2 * 100)}% of traced area)</dd>
                  <dt className="text-concrete-600">facade length</dt><dd>N {num(analysis.facadeLength.N, 1)} · E {num(analysis.facadeLength.E, 1)} · S {num(analysis.facadeLength.S, 1)} · W {num(analysis.facadeLength.W, 1)} m</dd>
                  <dt className="text-concrete-600">window-to-wall</dt><dd>N {num(analysis.wwr.N * 100)}% · E {num(analysis.wwr.E * 100)}% · S {num(analysis.wwr.S * 100)}% · W {num(analysis.wwr.W * 100)}%</dd>
                  <dt className="text-concrete-600">openings</dt><dd>{proposal.windows.length} windows, {proposal.doors.length} doors, {proposal.rooms.length} rooms</dd>
                </dl>
                <p className="mt-3 text-sm text-ink-2">
                  The thermal engine simulates a single zone as a rectangle with these facade lengths and window ratios. The 3D model shows your traced shape as a schematic massing, not an as-built model.
                  Confirming fixes this geometry for the run; any later edit unconfirms it.
                </p>
                {analysis.errors.length > 0 && <ul className="mt-2 list-inside list-disc text-sm text-partial">{analysis.errors.map((e) => <li key={e}>{e}</li>)}</ul>}
                <div className="mt-3 flex flex-wrap gap-2">
                  <Button variant="primary" onClick={confirm} disabled={!analysis.ok || isConfirmed}>{isConfirmed ? "Confirmed" : "Confirm geometry"}</Button>
                  <Button onClick={() => setStep("trace")}>Edit tracing</Button>
                </div>
                {confirmError && <div className="mt-2"><ErrorState message={confirmError} offline={false} /></div>}
                {isConfirmed && confirmed?.c.geometry_sha256 && <p className="mt-2 break-all font-mono text-[11px]">geometry_sha256 {confirmed.c.geometry_sha256}</p>}
              </Card>
              {viewer("h-[420px]")}
            </div>
          )}

          {step === "context" && <ContextForm ctx={ctx} defaults={defaults} buildingTypes={sample.building_types} onChange={setCtx} />}

          {step === "review" && proposal && (
            <div className="grid gap-4 lg:grid-cols-[3fr_2fr]">
              <Card eyebrow="Step 6" title="Review and run">
                <h3 className="font-display text-sm font-semibold">Assumptions for this run</h3>
                <ul className="mt-1 list-inside list-disc space-y-0.5 text-sm text-ink-2">
                  <li>Geometry: traced outline simulated as an equivalent rectangle; windows repeat on all {proposal.floors} floors.</li>
                  <li>Climate: synthetic hot season, scenario_not_forecast.</li>
                  <li>Mode: {ctx.mode === "conditioned" ? "air-conditioned, sensible cooling only" : "free-running, no cooling energy reported"}.</li>
                  <li>Building type {ctx.buildingType}; scenario {ctx.scenario.replace(/_/g, " ")}; priority {ctx.priority}; {ctx.budget ? `budget ${num(ctx.budget)} BDT (likely cost)` : "no budget limit"}.</li>
                  <li>{ENGINE_FIELDS.filter((k) => ctx.values[k] === defaults[k]).length} construction and use inputs left at engine defaults (not measured).</li>
                  <li>Every package of catalog interventions is simulated; costs are placeholder ranges.</li>
                </ul>
                {DEMO_MODE && (
                  <p className="mt-3 border-l-4 border-steel bg-paper-2 p-2 text-sm">
                    {exactSample
                      ? "Demo mode: these inputs match the stored sample run exactly. Its precomputed result will be replayed."
                      : "Demo mode: these inputs are not stored. Running replays the precomputed sample run instead, clearly marked; start the backend to simulate your own building."}
                  </p>
                )}
                <Button className="mt-4" variant="accent" onClick={run} disabled={!isConfirmed || stage >= 0}>
                  {DEMO_MODE ? "Replay precomputed run" : "Run analysis"}
                </Button>
                {!isConfirmed && <p className="mt-2 text-sm text-partial">Running is blocked until the geometry is confirmed.</p>}
                {runError && <div className="mt-2"><ErrorState message={runError} offline={false} /></div>}
              </Card>
              <Card eyebrow="Progress" title={DEMO_MODE ? "Replay (precomputed)" : "Analysis"}>
                <ol className="flex flex-col gap-2" aria-live="polite">
                  {STAGES.map((s, i) => {
                    const st = stage > i ? "done" : stage === i ? (DEMO_MODE ? "replaying" : "running") : "waiting";
                    return (
                      <li key={s} className="flex items-center justify-between gap-2 border-b border-concrete-200 pb-1 text-sm">
                        <span>{String(i + 1).padStart(2, "0")} {s}</span>
                        <span className={`font-mono text-xs ${st === "done" ? "text-passed" : st === "waiting" ? "text-concrete-600" : "text-accent"}`}>
                          {st === "done" ? "■ done" : st === "waiting" ? "□ waiting" : `◧ ${st}`}
                        </span>
                      </li>
                    );
                  })}
                </ol>
                {!DEMO_MODE && stage >= 0 && stage < STAGES.length && (
                  <div className="mt-3 h-1.5 bg-paper-2" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(progress * 100)} aria-label="Analysis progress">
                    <div className="h-full bg-accent transition-[width]" style={{ width: `${Math.round(progress * 100)}%` }} />
                  </div>
                )}
                {DEMO_MODE && <div className="mt-2"><IllustrativeBadge note="Stage timing in replay is not real compute time" /></div>}
              </Card>
            </div>
          )}

          <div className="mt-5 flex flex-wrap gap-2 border-t border-concrete-200 pt-4">
            {step !== "upload" && <Button onClick={() => setStep(order[order.indexOf(step) - 1])}>Back</Button>}
            {step !== "review" && step !== "upload" && (
              <Button variant="primary" onClick={next} disabled={!done[step]}>
                {step === "confirm" && !isConfirmed ? "Confirm geometry to continue" : "Next"}
              </Button>
            )}
          </div>
        </section>
      </div>
    </div>
  );
}
