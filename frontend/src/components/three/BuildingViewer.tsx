"use client";
import dynamic from "next/dynamic";
import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { Button, IllustrativeBadge } from "@/components/ui/primitives";
import { HEAT_GRADIENT } from "@/lib/tokens";
import type { CameraPreset, ModelInput, SceneProps } from "./Scene";

export type { ModelInput, ViewerGeometry } from "./Scene";

const Scene = dynamic(() => import("./Scene"), {
  ssr: false,
  loading: () => <div className="blueprint h-full w-full animate-pulse motion-reduce:animate-none" aria-hidden />,
});

function useMedia(query: string) {
  const [match, setMatch] = useState(false);
  useEffect(() => {
    const m = window.matchMedia(query);
    setMatch(m.matches);
    const on = () => setMatch(m.matches);
    m.addEventListener("change", on);
    return () => m.removeEventListener("change", on);
  }, [query]);
  return match;
}

function webglAvailable() {
  try {
    const c = document.createElement("canvas");
    return Boolean(c.getContext("webgl2") || c.getContext("webgl"));
  } catch {
    return false;
  }
}

export interface ViewerProps {
  models: ModelInput[];
  sun?: SceneProps["sun"];
  /** Controlled X-ray amount (0 solid, 1 wireframe), e.g. from scroll. Hides the slider. */
  xray?: number;
  /** Play the construction-lines-to-solid assembly once on mount (skipped with reduced motion). */
  assemble?: boolean;
  controls?: boolean;
  transparent?: boolean;
  className?: string;
  caption?: ReactNode;
  legend?: ReactNode;
  label: string;
  /** Called once the 3D scene has mounted (for example to hide a poster). */
  onReady?: () => void;
}

export function BuildingViewer({ models, sun = null, xray: xrayProp, assemble, controls = true, transparent, className = "h-[420px]", caption, legend, label, onReady }: ViewerProps) {
  const reducedMotion = useMedia("(prefers-reduced-motion: reduce)");
  const lowPower = useMedia("(pointer: coarse)");
  const [gl, setGl] = useState<boolean | null>(null);
  const [xrayState, setXray] = useState(0);
  const [section, setSection] = useState(1);
  const [preset, setPreset] = useState<CameraPreset>("iso");
  const [nonce, setNonce] = useState(0);
  const [dims, setDims] = useState(false);
  const [contrast, setContrast] = useState(false);
  const [assembly, setAssembly] = useState(assemble ? 1 : 0);
  const api = useRef<{ screenshot: () => string } | null>(null);

  useEffect(() => { setGl(webglAvailable()); }, []);
  useEffect(() => {
    if (!assemble || reducedMotion) return setAssembly(0);
    let raf = 0;
    const t0 = performance.now();
    const step = (t: number) => {
      const k = Math.min(1, (t - t0) / 1800);
      setAssembly(1 - k * k * (3 - 2 * k));
      if (k < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [assemble, reducedMotion]);

  const xray = Math.max(assembly, reducedMotion && xrayProp !== undefined ? 0 : xrayProp ?? xrayState);
  const onApi = useCallback((a: { screenshot: () => string }) => { api.current = a; onReady?.(); }, [onReady]);
  const choose = (p: CameraPreset) => { setPreset(p); setNonce((n) => n + 1); };
  const screenshot = () => {
    const url = api.current?.screenshot();
    if (!url) return;
    const a = document.createElement("a");
    a.href = url;
    a.download = `tensor-struct-${models.map((m) => m.id).join("-")}.png`;
    a.click();
  };
  const first = models[0]?.geometry;

  return (
    <figure className={`flex flex-col ${transparent ? "" : "border border-concrete-200 bg-paper"}`} aria-label={label}>
      <div className={`relative ${className}`} role="img" aria-label={`${label}. Drag to orbit, scroll to zoom.`}>
        {gl === false || !first ? (
          <PlanFallback models={models} />
        ) : gl ? (
          <Scene models={models} xray={xray} section={section} preset={preset} presetNonce={nonce} showDimensions={dims}
            highContrast={contrast} reducedMotion={reducedMotion} lowPower={lowPower} transparent={transparent} sun={sun} onApi={onApi} />
        ) : null}
        {legend && <div className="pointer-events-none absolute left-2 top-2 max-w-[70%]">{legend}</div>}
        {gl && <div className="absolute bottom-2 right-2 bg-paper/80"><IllustrativeBadge note="Trees and the human figure are scale cues, not run data" /></div>}
      </div>
      {controls && gl && (
        <div className="no-print flex flex-wrap items-center gap-x-4 gap-y-2 border-t border-concrete-200 px-3 py-2 text-xs">
          {xrayProp === undefined && (
            <label className="flex items-center gap-2 font-mono">
              Solid
              <input type="range" min={0} max={1} step={0.01} value={xrayState} onChange={(e) => setXray(Number(e.target.value))}
                className="w-24 accent-[var(--color-accent)]" aria-label="Solid to X-ray" />
              X-ray
            </label>
          )}
          <label className="flex items-center gap-2 font-mono">
            Section
            <input type="range" min={0.05} max={1} step={0.01} value={section} onChange={(e) => setSection(Number(e.target.value))}
              className="w-20 accent-[var(--color-accent)]" aria-label="Section cut height" />
          </label>
          <div className="flex gap-1" role="group" aria-label="Camera presets">
            {(["iso", "plan", "front"] as const).map((p) => (
              <Button key={p} size="sm" variant={preset === p ? "primary" : "secondary"} aria-pressed={preset === p} onClick={() => choose(p)}>
                {p === "iso" ? "Iso" : p === "plan" ? "Plan" : "Front"}
              </Button>
            ))}
          </div>
          <label className="flex items-center gap-1"><input type="checkbox" checked={dims} onChange={(e) => setDims(e.target.checked)} /> Dimensions</label>
          <label className="flex items-center gap-1"><input type="checkbox" checked={contrast} onChange={(e) => setContrast(e.target.checked)} /> High contrast</label>
          <Button size="sm" variant="ghost" onClick={screenshot}>Save PNG</Button>
        </div>
      )}
      {caption && <figcaption className="border-t border-concrete-200 px-3 py-2 font-mono text-[11px] text-ink-2">{caption}</figcaption>}
    </figure>
  );
}

/** Heat legend for the zone overlay; only rendered when a stored run drives the colours. */
export function HeatLegend({ range, runId, value, extra }: { range: [number, number]; runId: string; value?: number; extra?: ReactNode }) {
  return (
    <div className="border border-concrete-200 bg-paper/90 px-2 py-1.5 font-mono text-[11px] text-ink">
      <div className="flex items-center gap-2">
        Indoor °C {range[0]}
        <span className="inline-block h-2 w-20" style={{ background: HEAT_GRADIENT }} aria-hidden />
        {range[1]}
      </div>
      <div className="text-ink-2">{value !== undefined && <>now {value.toFixed(1)} °C · </>}run {runId}</div>
      {extra}
    </div>
  );
}

/** 2D fallback when WebGL is unavailable: plan outline, glazing ticks and a text summary. */
function PlanFallback({ models }: { models: ModelInput[] }) {
  const g = models[0]?.geometry;
  if (!g) return null;
  const xs = g.footprint.map((p) => p[0]), zs = g.footprint.map((p) => p[1]);
  const [minX, maxX, minZ, maxZ] = [Math.min(...xs), Math.max(...xs), Math.min(...zs), Math.max(...zs)];
  const pad = 2;
  return (
    <div className="flex h-full flex-col items-center justify-center gap-3 p-4 text-center text-sm text-ink-2">
      <svg viewBox={`${minX - pad} ${minZ - pad} ${maxX - minX + 2 * pad} ${maxZ - minZ + 2 * pad}`} className="h-2/3 max-w-full" aria-hidden>
        <polygon points={g.footprint.map((p) => p.join(",")).join(" ")} fill="var(--color-paper-2)" stroke="var(--color-ink)" strokeWidth={0.25} />
      </svg>
      <p className="font-semibold text-ink">3D view unavailable (WebGL is off or unsupported). Showing the plan.</p>
      <p className="font-mono text-xs">
        {g.floors} floors × {g.floor_height_m.toFixed(1)} m · WWR N {(g.wwr.N * 100).toFixed(0)}% E {(g.wwr.E * 100).toFixed(0)}% S {(g.wwr.S * 100).toFixed(0)}% W {(g.wwr.W * 100).toFixed(0)}%
      </p>
    </div>
  );
}
