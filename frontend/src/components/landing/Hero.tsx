"use client";
import { useEffect, useRef, useState } from "react";
import { BuildingViewer } from "@/components/three/BuildingViewer";
import { ButtonLink } from "@/components/ui/primitives";
import type { Report, Viz } from "@/lib/api";
import { modelFor } from "@/lib/vizModel";

/** Line-drawn axonometric poster shown until the 3D scene mounts (no image files). */
function Poster() {
  const floors = 5;
  return (
    <svg viewBox="0 0 400 360" className="h-full w-full text-blueprint" aria-hidden>
      <g fill="none" stroke="currentColor" strokeWidth="1.2">
        <path d="M120 300 L200 340 L320 280 L240 240 Z" pathLength={1} className="draw-line" />
        {Array.from({ length: floors + 1 }, (_, i) => (
          <path key={i} d={`M120 ${300 - i * 44} L200 ${340 - i * 44} L320 ${280 - i * 44}`} pathLength={1} className="draw-line" style={{ animationDelay: `${i * 0.12}s` }} />
        ))}
        <path d={`M120 300 V${300 - floors * 44} M200 340 V${340 - floors * 44} M320 280 V${280 - floors * 44}`} pathLength={1} className="draw-line" />
        <path d={`M120 ${300 - floors * 44} L240 ${240 - floors * 44} L320 ${280 - floors * 44}`} pathLength={1} className="draw-line" strokeDasharray="4 4" />
      </g>
    </svg>
  );
}

export function Hero({ report, viz }: { report: Report | null; viz: Viz | null }) {
  const section = useRef<HTMLElement>(null);
  const [progress, setProgress] = useState(0);
  const [ready, setReady] = useState(false);
  const [xrayOn, setXrayOn] = useState(false);

  useEffect(() => {
    let raf = 0;
    const onScroll = () => {
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => {
        const el = section.current;
        if (!el) return;
        const r = el.getBoundingClientRect();
        const travel = r.height - window.innerHeight;
        setProgress(travel > 0 ? Math.min(1, Math.max(0, -r.top / travel)) : 0);
      });
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => { window.removeEventListener("scroll", onScroll); cancelAnimationFrame(raf); };
  }, []);

  const k = Math.min(1, Math.max(0, (progress - 0.1) / 0.7));
  const xray = xrayOn ? 1 : k * k * (3 - 2 * k);

  return (
    <section ref={section} className="relative motion-safe:h-[180vh]" aria-label="Introduction">
      <div className="dusk sticky top-12 flex min-h-[600px] items-center overflow-hidden motion-safe:h-[calc(100svh-3rem)]">
        <div className="blueprint fade-grid pointer-events-none absolute inset-0 opacity-60" aria-hidden />
        <div className="relative mx-auto grid w-full max-w-page gap-6 px-4 py-10 lg:grid-cols-12 lg:items-center">
          <div className="lg:col-span-5">
            <p className="font-mono text-xs uppercase tracking-widest text-accent">Passive cooling · retrofit decisions · Dhaka</p>
            <h1 className="mt-3 font-display text-4xl font-semibold leading-[1.05] tracking-tight md:text-hero">
              See which retrofit keeps a concrete building cooler, and what it costs.
            </h1>
            <p className="mt-5 max-w-lg text-ink-2">
              Trace a floor plan, simulate every combination of interventions hour by hour, and compare cost against comfort with
              uncertainty bands. Every number traces to a stored run.
            </p>
            <div className="mt-7 flex flex-wrap gap-3">
              <ButtonLink href={report ? `/runs/${report.run_id}` : "/runs"} variant="primary">Explore the demo</ButtonLink>
              <ButtonLink href="/analyze?sample=1">Try the sample building</ButtonLink>
            </div>
          </div>
          <div className="lg:col-span-7">
            <div className="relative h-[46vh] min-h-[320px] lg:h-[66vh]">
              {!ready && <div className="absolute inset-0 p-6"><Poster /></div>}
              {report && viz && (
                <BuildingViewer className="h-[46vh] min-h-[320px] lg:h-[66vh]" transparent controls={false} assemble xray={xray} onReady={() => setReady(true)}
                  label={`Building from stored run ${report.run_id}`} models={[modelFor(viz, report.baseline_id, null)]} />
              )}
            </div>
            <div className="mt-2 flex flex-wrap items-center justify-between gap-3 font-mono text-[11px] text-ink-2">
              <span>{viz?.geometry.label ?? "Schematic massing"} · run {report?.run_id ?? "…"}</span>
              <span className="flex items-center gap-2">
                <span className="hidden motion-safe:inline">Scroll: solid → X-ray</span>
                <span className="relative hidden h-1 w-24 bg-concrete-200 motion-safe:inline-block" aria-hidden>
                  <span className="absolute inset-y-0 left-0 bg-accent" style={{ width: `${xray * 100}%` }} />
                </span>
                <button type="button" onClick={() => setXrayOn((v) => !v)} aria-pressed={xrayOn} className="border border-ink px-2 py-0.5 text-ink">
                  {xrayOn ? "Solid view" : "X-ray view"}
                </button>
              </span>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
