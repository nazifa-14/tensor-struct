"use client";
import dynamic from "next/dynamic";
import { useEffect, useState, type ReactNode } from "react";
import type { MassingProps } from "./Massing";
import { TEMP_GRADIENT } from "@/lib/tempColor";
import { num } from "@/lib/format";

const Massing = dynamic(() => import("./Massing"), {
  ssr: false,
  loading: () => <div className="hatch h-full w-full" aria-hidden />,
});

function webglAvailable() {
  try {
    const c = document.createElement("canvas");
    return Boolean(c.getContext("webgl2") || c.getContext("webgl"));
  } catch {
    return false;
  }
}

export function MassingView({ caption, className = "h-[380px]", ...props }: MassingProps & { caption: ReactNode; className?: string }) {
  const [gl, setGl] = useState<boolean | null>(null);
  useEffect(() => setGl(webglAvailable()), []);
  const b = props.building;

  return (
    <figure className="flex flex-col border border-concrete-200 bg-paper">
      <div className={`relative ${className}`}
        role="img"
        aria-label={`3D massing: ${num(b.width_m, 1)} m by ${num(b.depth_m, 1)} m, ${b.floors} floors. ${props.tempC === null ? "" : `Indoor ${num(props.tempC, 1)} °C.`} Drag to orbit.`}>
        {gl === false ? (
          <div className="flex h-full flex-col items-center justify-center gap-2 p-6 text-center text-sm text-ink-2">
            <p className="font-semibold">3D view unavailable (WebGL is off or unsupported).</p>
            <p className="font-mono text-xs">
              Footprint {num(b.width_m, 1)} × {num(b.depth_m, 1)} m · {b.floors} floors × {num(b.floor_height_m, 1)} m
            </p>
          </div>
        ) : (
          gl && <Massing {...props} />
        )}
      </div>
      <figcaption className="flex flex-wrap items-center justify-between gap-2 border-t border-concrete-200 px-3 py-2 font-mono text-[11px] text-ink-2">
        <span>{caption}</span>
        {props.tempC !== null && (
          <span className="flex items-center gap-2">
            {num(props.tempRange[0])}°C
            <span className="inline-block h-2 w-20" style={{ background: TEMP_GRADIENT }} aria-hidden />
            {num(props.tempRange[1])}°C indoor
          </span>
        )}
      </figcaption>
    </figure>
  );
}
