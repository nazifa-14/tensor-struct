import type { ReactNode } from "react";
import type { GateStatus } from "@/lib/api";
import { STATUS_TEXT } from "@/lib/format";

const TONES = {
  neutral: "border-concrete-400 text-ink-2",
  accent: "border-accent text-accent",
  steel: "border-steel text-steel",
  warn: "border-partial text-partial",
  passed: "border-pass text-pass",
  partial: "border-partial text-partial",
  pending: "border-pending text-pending",
  failed: "border-fail text-fail",
};

export function Badge({ tone = "neutral", children }: { tone?: keyof typeof TONES; children: ReactNode }) {
  return (
    <span className={`inline-flex items-center gap-1 border px-2 py-0.5 font-mono text-[11px] uppercase tracking-wide ${TONES[tone]}`}>
      {children}
    </span>
  );
}

export function StatusBadge({ status }: { status: GateStatus }) {
  const mark = { passed: "■", partial: "◩", pending: "□", failed: "✕" }[status];
  return (
    <Badge tone={status}>
      <span aria-hidden>{mark}</span> {STATUS_TEXT[status]}
    </Badge>
  );
}

/** Dimension line with end ticks, used as a tile header motif. */
export function DimensionLine({ label }: { label: string }) {
  return (
    <div className="flex items-center gap-2 text-concrete-600" aria-hidden>
      <svg className="h-3 flex-1" preserveAspectRatio="none" viewBox="0 0 100 12">
        <line x1="0" y1="2" x2="0" y2="10" stroke="currentColor" vectorEffect="non-scaling-stroke" />
        <line x1="0" y1="6" x2="100" y2="6" stroke="currentColor" vectorEffect="non-scaling-stroke" />
        <line x1="100" y1="2" x2="100" y2="10" stroke="currentColor" vectorEffect="non-scaling-stroke" />
      </svg>
      <span className="font-mono text-[10px] uppercase tracking-widest">{label}</span>
    </div>
  );
}

export function Tile({ label, value, unit, note }: { label: string; value: ReactNode; unit?: string; note?: ReactNode }) {
  return (
    <div className="chamfer flex flex-col gap-2 bg-paper-2 p-4">
      <DimensionLine label={label} />
      <div className="font-mono text-2xl text-ink">
        {value}
        {unit && <span className="ml-1 text-sm text-concrete-600">{unit}</span>}
      </div>
      {note && <div className="text-xs text-ink-2">{note}</div>}
    </div>
  );
}

export function Section({ id, eyebrow, title, children, className = "" }: {
  id?: string;
  eyebrow?: string;
  title: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section id={id} className={`scroll-mt-20 py-12 ${className}`}>
      {eyebrow && <p className="font-mono text-xs uppercase tracking-widest text-accent">{eyebrow}</p>}
      <h2 className="mt-1 font-display text-2xl font-semibold tracking-tight md:text-3xl">{title}</h2>
      <div className="mt-6">{children}</div>
    </section>
  );
}

export function TrussDivider() {
  return (
    <svg className="h-4 w-full text-concrete-400" aria-hidden preserveAspectRatio="none">
      <defs>
        <pattern id="truss" width="32" height="16" patternUnits="userSpaceOnUse">
          <path d="M0 15.5H32M0 0.5H32M0 15.5L16 0.5L32 15.5" fill="none" stroke="currentColor" strokeWidth="1" />
        </pattern>
      </defs>
      <rect width="100%" height="16" fill="url(#truss)" />
    </svg>
  );
}

export function Loading({ label = "Loading stored run data" }: { label?: string }) {
  return (
    <div role="status" className="hatch flex h-40 items-center justify-center border border-concrete-200">
      <span className="bg-paper px-3 py-1 font-mono text-xs text-ink-2">{label}…</span>
    </div>
  );
}

export function ErrorState({ message }: { message: string }) {
  return (
    <div role="alert" className="border border-fail bg-paper-2 p-4 text-sm">
      <p className="font-semibold text-fail">Could not load data</p>
      <p className="mt-1 text-ink-2">{message}</p>
    </div>
  );
}

export function Mono({ children }: { children: ReactNode }) {
  return <span className="break-all font-mono text-xs">{children}</span>;
}
