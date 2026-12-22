"use client";
import { useEffect, useRef, useState, type PointerEvent } from "react";
import { DEFAULT_SILL_M } from "@/lib/geometry";
import { edgeLengthM, fitOpening, nearestEdge, snapPoint, type Calibration, type Px, type TraceState } from "@/lib/trace";

export type Tool = "select" | "outline" | "room" | "window" | "door";
export type Selection =
  | { kind: "vertex"; target: "outline" | number; index: number }
  | { kind: "window" | "door"; index: number }
  | { kind: "room"; index: number }
  | null;

export interface PlanEditorProps {
  image: { url: string; w: number; h: number };
  mode: "scale" | "trace";
  trace: TraceState;
  calib: Calibration | null;
  tool: Tool;
  selection: Selection;
  snap: boolean;
  zoom: number;
  scalePts: Px[];
  onScalePts: (pts: Px[]) => void;
  onChange: (next: TraceState, transient?: boolean) => void;
  onDragStart: () => void;
  onSelect: (s: Selection) => void;
}

const HANDLE = 7; // screen px

function insidePolygon([x, y]: Px, pts: Px[]) {
  let inside = false;
  for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
    const [xi, yi] = pts[i], [xj, yj] = pts[j];
    if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

export function openingSegment(t: TraceState, edge: number, offsetM: number, widthM: number, pxPerM: number): [Px, Px] | null {
  const a = t.outline[edge], b = t.outline[(edge + 1) % t.outline.length];
  if (!a || !b) return null;
  const len = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
  const ux = (b[0] - a[0]) / len, uy = (b[1] - a[1]) / len;
  const s = (offsetM - widthM / 2) * pxPerM, e = (offsetM + widthM / 2) * pxPerM;
  return [[a[0] + ux * s, a[1] + uy * s], [a[0] + ux * e, a[1] + uy * e]];
}

export function PlanEditor(props: PlanEditorProps) {
  const { image, mode, trace, calib, tool, selection, snap, zoom, scalePts } = props;
  const svg = useRef<SVGSVGElement>(null);
  const [k, setK] = useState(1); // rendered screen px per image px
  const [hoverPt, setHoverPt] = useState<Px | null>(null);
  const [roomDraft, setRoomDraft] = useState<Px[]>([]);
  const drag = useRef<Exclude<Selection, null> | null>(null);

  useEffect(() => {
    const el = svg.current;
    if (!el) return;
    const ro = new ResizeObserver(() => setK(el.getBoundingClientRect().width / image.w || 1));
    ro.observe(el);
    return () => ro.disconnect();
  }, [image.w]);
  useEffect(() => { setRoomDraft([]); }, [tool]);

  const tol = HANDLE * 1.6 / k;
  const toImg = (e: PointerEvent): Px => {
    const r = svg.current!.getBoundingClientRect();
    return [((e.clientX - r.left) / r.width) * image.w, ((e.clientY - r.top) / r.height) * image.h];
  };
  const near = (a: Px, b: Px) => Math.hypot(a[0] - b[0], a[1] - b[1]) <= tol;
  const allVertices = [...trace.outline, ...trace.rooms.flatMap((r) => r.polygon)];

  const down = (e: PointerEvent) => {
    const raw = toImg(e);
    if (mode === "scale") return props.onScalePts(scalePts.length >= 2 ? [raw] : [...scalePts, raw]);
    if (tool === "outline") {
      if (trace.closed) return;
      const pts = trace.outline;
      if (pts.length >= 3 && near(raw, pts[0])) return props.onChange({ ...trace, closed: true });
      return props.onChange({ ...trace, outline: [...pts, snapPoint(raw, pts.at(-1), allVertices, tol, snap)] });
    }
    if (tool === "room") {
      if (roomDraft.length >= 3 && near(raw, roomDraft[0])) {
        props.onChange({ ...trace, rooms: [...trace.rooms, { name: `Room ${trace.rooms.length + 1}`, polygon: roomDraft }] });
        props.onSelect({ kind: "room", index: trace.rooms.length });
        return setRoomDraft([]);
      }
      return setRoomDraft([...roomDraft, snapPoint(raw, roomDraft.at(-1), allVertices, tol, snap)]);
    }
    if ((tool === "window" || tool === "door") && trace.closed && calib) {
      const ne = nearestEdge(trace.outline, raw);
      if (ne.dist > tol * 1.5) return;
      const L = edgeLengthM(trace, calib, ne.edge);
      const fit = fitOpening(L, ne.t * L, tool === "window" ? 1.5 : 0.9);
      if (tool === "window") {
        props.onChange({ ...trace, windows: [...trace.windows, { edge: ne.edge, ...fit, height_m: 1.5, sill_m: DEFAULT_SILL_M }] });
        props.onSelect({ kind: "window", index: trace.windows.length });
      } else {
        props.onChange({ ...trace, doors: [...trace.doors, { edge: ne.edge, ...fit }] });
        props.onSelect({ kind: "door", index: trace.doors.length });
      }
      return;
    }
    if (tool === "select") {
      const oi = trace.outline.findIndex((p) => near(raw, p));
      if (oi >= 0) return startDrag({ kind: "vertex", target: "outline", index: oi }, e);
      for (const [ri, r] of trace.rooms.entries()) {
        const vi = r.polygon.findIndex((p) => near(raw, p));
        if (vi >= 0) return startDrag({ kind: "vertex", target: ri, index: vi }, e);
      }
      if (calib) {
        for (const kind of ["window", "door"] as const) {
          const list = kind === "window" ? trace.windows : trace.doors;
          const hit = list.findIndex((o) => {
            const seg = openingSegment(trace, o.edge, o.offset_m, o.width_m, calib.pxPerM);
            return seg && nearestEdge([seg[0], seg[1]], raw).dist <= tol;
          });
          if (hit >= 0) return props.onSelect({ kind, index: hit });
        }
      }
      const room = trace.rooms.findIndex((r) => insidePolygon(raw, r.polygon));
      props.onSelect(room >= 0 ? { kind: "room", index: room } : null);
    }
  };

  const startDrag = (s: Exclude<Selection, null>, e: PointerEvent) => {
    drag.current = s;
    props.onDragStart();
    props.onSelect(s);
    (e.target as Element).setPointerCapture?.(e.pointerId);
  };

  const move = (e: PointerEvent) => {
    const p = toImg(e);
    setHoverPt(p);
    const d = drag.current;
    if (d?.kind !== "vertex") return;
    if (d.target === "outline") {
      const outline = trace.outline.map((q, i) => (i === d.index ? p : q));
      props.onChange({ ...trace, outline }, true);
    } else {
      const rooms = trace.rooms.map((r, ri) => (ri === d.target ? { ...r, polygon: r.polygon.map((q, i) => (i === d.index ? p : q)) } : r));
      props.onChange({ ...trace, rooms }, true);
    }
  };

  const draft = tool === "outline" && !trace.closed ? trace.outline : tool === "room" ? roomDraft : [];
  const last = draft.at(-1);
  const rubber = last && hoverPt ? snapPoint(hoverPt, last, allVertices, tol, snap) : null;
  const pts = (list: Px[]) => list.map((p) => p.join(",")).join(" ");
  const sel = (s: Selection) => JSON.stringify(s) === JSON.stringify(selection);
  const cursor = mode === "scale" || tool !== "select" ? "crosshair" : "default";

  return (
    <div className="max-h-[70vh] overflow-auto border border-concrete-200 bg-white">
      <svg ref={svg} viewBox={`0 0 ${image.w} ${image.h}`} style={{ width: `${zoom * 100}%`, cursor, touchAction: "none" }}
        className="block select-none" role="application"
        aria-label={mode === "scale" ? "Plan: click two points a known distance apart" : `Plan tracer, ${tool} tool`}
        onPointerDown={down} onPointerMove={move} onPointerUp={() => (drag.current = null)} onPointerLeave={() => setHoverPt(null)}>
        <image href={image.url} width={image.w} height={image.h} opacity={0.85} />

        {trace.rooms.map((r, ri) => (
          <g key={ri}>
            <polygon points={pts(r.polygon)} fill={sel({ kind: "room", index: ri }) ? "rgb(58 90 122 / 0.18)" : "rgb(58 90 122 / 0.06)"}
              stroke="var(--color-blueprint)" strokeDasharray="6 4" strokeWidth={1.5} vectorEffect="non-scaling-stroke" />
            <text x={r.polygon.reduce((s, p) => s + p[0], 0) / r.polygon.length} y={r.polygon.reduce((s, p) => s + p[1], 0) / r.polygon.length + 20 / k}
              textAnchor="middle" fontSize={11 / k} className="pointer-events-none fill-blueprint font-mono" paintOrder="stroke" stroke="#fff" strokeWidth={3 / k}>
              ▸ {r.name}
            </text>
          </g>
        ))}

        {trace.outline.length > 0 && (trace.closed
          ? <polygon points={pts(trace.outline)} fill="rgb(166 70 31 / 0.08)" stroke="var(--color-accent)" strokeWidth={2.5} vectorEffect="non-scaling-stroke" />
          : <polyline points={pts(trace.outline)} fill="none" stroke="var(--color-accent)" strokeWidth={2.5} vectorEffect="non-scaling-stroke" />)}

        {draft.length > 0 && tool === "room" && <polyline points={pts(draft)} fill="none" stroke="var(--color-blueprint)" strokeWidth={2} vectorEffect="non-scaling-stroke" />}
        {rubber && last && <line x1={last[0]} y1={last[1]} x2={rubber[0]} y2={rubber[1]} stroke="var(--color-ink)" strokeDasharray="4 3" vectorEffect="non-scaling-stroke" />}

        {calib && trace.closed && trace.outline.map((a, i) => {
          const b = trace.outline[(i + 1) % trace.outline.length];
          return (
            <text key={i} x={(a[0] + b[0]) / 2} y={(a[1] + b[1]) / 2 - 6 / k} textAnchor="middle" fontSize={11 / k}
              className="pointer-events-none fill-ink font-mono" paintOrder="stroke" stroke="#fff" strokeWidth={3 / k}>
              {edgeLengthM(trace, calib, i).toFixed(2)} m
            </text>
          );
        })}

        {calib && (["window", "door"] as const).flatMap((kind) => (kind === "window" ? trace.windows : trace.doors).map((o, i) => {
          const seg = openingSegment(trace, o.edge, o.offset_m, o.width_m, calib.pxPerM);
          if (!seg) return null;
          const active = sel({ kind, index: i });
          return (
            <line key={`${kind}${i}`} x1={seg[0][0]} y1={seg[0][1]} x2={seg[1][0]} y2={seg[1][1]}
              stroke={kind === "window" ? "var(--color-blueprint)" : "var(--color-partial)"} strokeWidth={active ? 9 : 6}
              strokeLinecap="butt" vectorEffect="non-scaling-stroke" opacity={active ? 1 : 0.85} />
          );
        }))}

        {(tool === "select" || tool === "outline") && trace.outline.map((p, i) => (
          <rect key={`v${i}`} x={p[0] - HANDLE / k / 2} y={p[1] - HANDLE / k / 2} width={HANDLE / k} height={HANDLE / k}
            fill={sel({ kind: "vertex", target: "outline", index: i }) ? "var(--color-accent)" : "#fff"} stroke="var(--color-accent)" vectorEffect="non-scaling-stroke" />
        ))}
        {tool === "select" && trace.rooms.flatMap((r, ri) => r.polygon.map((p, i) => (
          <rect key={`r${ri}-${i}`} x={p[0] - HANDLE / k / 2.5} y={p[1] - HANDLE / k / 2.5} width={HANDLE / k / 1.25} height={HANDLE / k / 1.25}
            fill="#fff" stroke="var(--color-blueprint)" vectorEffect="non-scaling-stroke" />
        )))}

        {mode === "scale" && scalePts.map((p, i) => (
          <circle key={i} cx={p[0]} cy={p[1]} r={6 / k} fill="var(--color-accent)" stroke="#fff" strokeWidth={2} vectorEffect="non-scaling-stroke" />
        ))}
        {mode === "scale" && scalePts.length === 2 && (
          <line x1={scalePts[0][0]} y1={scalePts[0][1]} x2={scalePts[1][0]} y2={scalePts[1][1]} stroke="var(--color-accent)" strokeWidth={2} vectorEffect="non-scaling-stroke" />
        )}

        {calib && (
          <g transform={`translate(${image.w - 40 / k} ${image.h - 40 / k}) rotate(${calib.northDeg})`} className="pointer-events-none">
            <path d={`M0 ${-22 / k} L${-8 / k} ${10 / k} L0 ${4 / k} L${8 / k} ${10 / k} Z`} fill="var(--color-accent)" />
            <text y={-26 / k} textAnchor="middle" fontSize={12 / k} className="fill-accent font-mono">N</text>
          </g>
        )}
      </svg>
    </div>
  );
}
