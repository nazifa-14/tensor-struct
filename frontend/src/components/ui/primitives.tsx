import Link from "next/link";
import type { ButtonHTMLAttributes, ComponentProps, ReactNode } from "react";

export type GateStatus = "passed" | "partial" | "pending" | "unverified" | "failed";

/* ---------- Button ---------- */
const BUTTON = {
  primary: "chamfer bg-ink text-paper hover:bg-accent-strong",
  accent: "chamfer bg-accent text-white hover:bg-accent-strong",
  secondary: "border border-ink text-ink hover:bg-paper-2",
  ghost: "text-ink-2 hover:text-ink hover:bg-paper-2",
};
const SIZE = { sm: "px-3 py-1.5 text-xs", md: "px-5 py-2.5 text-sm" };
type Variant = keyof typeof BUTTON;
const btnClass = (v: Variant, s: keyof typeof SIZE, extra = "") =>
  `inline-flex items-center justify-center gap-2 font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-45 ${BUTTON[v]} ${SIZE[s]} ${extra}`;

export function Button({ variant = "secondary", size = "md", className, ...rest }:
  ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; size?: keyof typeof SIZE }) {
  return <button type="button" {...rest} className={btnClass(variant, size, className)} />;
}

export function ButtonLink({ variant = "secondary", size = "md", className, ...rest }:
  ComponentProps<typeof Link> & { variant?: Variant; size?: keyof typeof SIZE }) {
  return <Link {...rest} className={btnClass(variant, size, className)} />;
}

/* ---------- Card ---------- */
export function Card({ title, eyebrow, actions, children, className = "", padded = true }: {
  title?: ReactNode; eyebrow?: string; actions?: ReactNode; children: ReactNode; className?: string; padded?: boolean;
}) {
  return (
    <section className={`min-w-0 border border-concrete-200 bg-surface ${className}`}>
      {(title || eyebrow || actions) && (
        <header className="flex items-start justify-between gap-3 border-b border-concrete-200 px-4 py-3">
          <div>
            {eyebrow && <p className="font-mono text-[11px] uppercase tracking-widest text-accent">{eyebrow}</p>}
            {title && <h3 className="font-display text-base font-semibold">{title}</h3>}
          </div>
          {actions}
        </header>
      )}
      <div className={padded ? "p-4" : ""}>{children}</div>
    </section>
  );
}

/* ---------- Badges and status ---------- */
const TONES = {
  neutral: "border-concrete-400 text-ink-2",
  accent: "border-accent text-accent",
  steel: "border-steel text-steel",
  warn: "border-partial text-partial",
  passed: "border-passed text-passed",
  partial: "border-partial text-partial",
  pending: "border-pending text-pending",
  unverified: "border-unverified text-unverified",
  failed: "border-failed text-failed",
};

export function Badge({ tone = "neutral", children, title }: { tone?: keyof typeof TONES; children: ReactNode; title?: string }) {
  return (
    <span title={title} className={`inline-flex items-center gap-1 whitespace-nowrap border px-1.5 py-0.5 font-mono text-[11px] uppercase tracking-wide ${TONES[tone]}`}>
      {children}
    </span>
  );
}

const STATUS_MARK: Record<GateStatus, string> = { passed: "■", partial: "◩", pending: "□", unverified: "?", failed: "✕" };
const STATUS_WORD: Record<GateStatus, string> = { passed: "Passed", partial: "Partial", pending: "Pending", unverified: "Unverified", failed: "Failed" };

export function StatusBadge({ status }: { status: GateStatus }) {
  return <Badge tone={status}><span aria-hidden>{STATUS_MARK[status]}</span> {STATUS_WORD[status]}</Badge>;
}

/** Marks anything not driven by a stored run. */
export function IllustrativeBadge({ note }: { note?: string }) {
  return <Badge tone="unverified" title={note ?? "Not driven by a stored run"}><span aria-hidden>◇</span> Illustrative</Badge>;
}

export function StatusChip({ label, value, tone = "steel", href }: { label: string; value: ReactNode; tone?: keyof typeof TONES; href?: string }) {
  const body = (
    <span className={`inline-flex items-center gap-2 border px-2 py-1 font-mono text-[11px] ${TONES[tone]}`}>
      <span className="uppercase tracking-wide">{label}</span>
      <span className="text-ink-2">{value}</span>
    </span>
  );
  return href ? <Link href={href} className="inline-flex">{body}</Link> : body;
}

/* ---------- Measurement motifs ---------- */
export function DimensionLine({ label, className = "" }: { label?: string; className?: string }) {
  return (
    <div className={`flex items-center gap-2 text-concrete-600 ${className}`} aria-hidden>
      <svg className="h-3 flex-1" preserveAspectRatio="none" viewBox="0 0 100 12">
        <line x1="0" y1="2" x2="0" y2="10" stroke="currentColor" vectorEffect="non-scaling-stroke" />
        <line x1="0" y1="6" x2="100" y2="6" stroke="currentColor" vectorEffect="non-scaling-stroke" />
        <line x1="100" y1="2" x2="100" y2="10" stroke="currentColor" vectorEffect="non-scaling-stroke" />
      </svg>
      {label && <span className="font-mono text-[10px] uppercase tracking-widest">{label}</span>}
    </div>
  );
}

export function MetricTile({ label, value, unit, note, source }: {
  label: string; value: ReactNode; unit?: string; note?: ReactNode; source?: string;
}) {
  return (
    <div className="flex flex-col gap-1.5 border border-concrete-200 bg-surface p-3">
      <DimensionLine label={label} />
      <div className="font-mono text-xl leading-tight text-ink">
        {value}
        {unit && <span className="ml-1 text-xs text-concrete-600">{unit}</span>}
      </div>
      {note && <div className="text-xs text-ink-2">{note}</div>}
      {source && <div className="font-mono text-[10px] text-concrete-600">{source}</div>}
    </div>
  );
}

export function SectionDivider({ variant = "truss" }: { variant?: "truss" | "cubes" | "cut" }) {
  if (variant === "cut") {
    return (
      <div className="flex items-center gap-3 py-2 text-concrete-400" aria-hidden>
        <span className="font-mono text-[10px] text-accent">A</span>
        <span className="h-px flex-1 bg-current [mask-image:repeating-linear-gradient(90deg,#000_0_12px,transparent_12px_16px,#000_16px_18px,transparent_18px_22px)]" />
        <span className="font-mono text-[10px] text-accent">A</span>
      </div>
    );
  }
  const id = `div-${variant}`;
  return (
    <svg className="h-4 w-full text-concrete-400" aria-hidden preserveAspectRatio="none">
      <defs>
        {variant === "truss" ? (
          <pattern id={id} width="32" height="16" patternUnits="userSpaceOnUse">
            <path d="M0 15.5H32M0 0.5H32M0 15.5L16 0.5L32 15.5" fill="none" stroke="currentColor" />
          </pattern>
        ) : (
          <pattern id={id} width="28" height="16" patternUnits="userSpaceOnUse">
            <path d="M14 0.5L27 7.5L14 15.5L1 7.5Z M14 0.5V8 M1 7.5L14 8 L27 7.5" fill="none" stroke="currentColor" />
          </pattern>
        )}
      </defs>
      <rect width="100%" height="16" fill={`url(#${id})`} />
    </svg>
  );
}

/* ---------- States ---------- */
export function Skeleton({ label = "Loading stored run data", className = "h-40" }: { label?: string; className?: string }) {
  return (
    <div role="status" aria-live="polite" className={`hatch-concrete flex animate-pulse items-center justify-center border border-concrete-200 motion-reduce:animate-none ${className}`}>
      <span className="bg-paper px-3 py-1 font-mono text-xs text-ink-2">{label}…</span>
    </div>
  );
}

export function EmptyState({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="blueprint flex flex-col items-center gap-2 border border-dashed border-concrete-400 px-6 py-10 text-center">
      <p className="font-display text-lg font-semibold">{title}</p>
      {children && <div className="max-w-md text-sm text-ink-2">{children}</div>}
      {action}
    </div>
  );
}

export function ErrorState({ message, offline }: { message: string; offline?: boolean }) {
  const isOffline = offline ?? (typeof navigator !== "undefined" && !navigator.onLine);
  return (
    <div role="alert" className="border-l-4 border-failed bg-paper-2 p-4 text-sm">
      <p className="font-semibold text-failed">{isOffline ? "You appear to be offline" : "Could not load data"}</p>
      <p className="mt-1 text-ink-2">{isOffline ? "Reconnect and reload the page. Nothing was changed." : message}</p>
    </div>
  );
}

export function Mono({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <span className={`break-all font-mono text-xs ${className}`}>{children}</span>;
}

/* ---------- Page structure ---------- */
export function PageHeader({ eyebrow, title, children, actions }: { eyebrow?: string; title: ReactNode; children?: ReactNode; actions?: ReactNode }) {
  return (
    <header className="flex flex-col gap-3 border-b border-concrete-200 pb-5 md:flex-row md:items-end md:justify-between">
      <div>
        {eyebrow && <p className="font-mono text-xs uppercase tracking-widest text-accent">{eyebrow}</p>}
        <h1 className="mt-1 font-display text-2xl font-semibold tracking-tight">{title}</h1>
        {children && <div className="mt-2 max-w-3xl text-sm text-ink-2">{children}</div>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </header>
  );
}

export function Section({ id, eyebrow, title, children, className = "" }: {
  id?: string; eyebrow?: string; title: string; children: ReactNode; className?: string;
}) {
  return (
    <section id={id} className={`scroll-mt-24 py-14 ${className}`}>
      {eyebrow && <p className="font-mono text-xs uppercase tracking-widest text-accent">{eyebrow}</p>}
      <h2 className="mt-1 font-display text-2xl font-semibold tracking-tight">{title}</h2>
      <div className="mt-6">{children}</div>
    </section>
  );
}
