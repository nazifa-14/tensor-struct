"use client";
import { useEffect, useId, useRef, type KeyboardEvent, type ReactNode } from "react";

/* ---------- Tabs (WAI-ARIA tabs pattern, arrow-key navigation) ---------- */
export function Tabs<T extends string>({ tabs, value, onChange, label }: {
  tabs: { id: T; label: ReactNode }[]; value: T; onChange: (id: T) => void; label: string;
}) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);
  const onKey = (e: KeyboardEvent, i: number) => {
    const d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    if (!d) return;
    const next = (i + d + tabs.length) % tabs.length;
    onChange(tabs[next].id);
    refs.current[next]?.focus();
  };
  return (
    <div role="tablist" aria-label={label} className="inline-flex border border-concrete-200 bg-paper-2 p-0.5">
      {tabs.map((t, i) => (
        <button key={t.id} ref={(el) => { refs.current[i] = el; }} role="tab" type="button"
          aria-selected={t.id === value} tabIndex={t.id === value ? 0 : -1}
          onKeyDown={(e) => onKey(e, i)} onClick={() => onChange(t.id)}
          className={`px-3 py-1.5 font-mono text-xs ${t.id === value ? "bg-ink text-paper" : "text-ink-2 hover:text-ink"}`}>
          {t.label}
        </button>
      ))}
    </div>
  );
}

/* ---------- Stepper ---------- */
export type StepState = "complete" | "current" | "upcoming" | "blocked";

export function Stepper({ steps, onSelect, horizontal = false }: {
  steps: { id: string; label: string; state: StepState; hint?: string }[];
  onSelect?: (id: string) => void;
  horizontal?: boolean;
}) {
  const mark = { complete: "■", current: "◧", upcoming: "□", blocked: "⊘" };
  return (
    <ol className={horizontal ? "relative flex gap-px overflow-x-auto" : "relative flex flex-col gap-px"} aria-label="Steps">
      {steps.map((s, i) => {
        const clickable = onSelect && s.state !== "blocked" && s.state !== "upcoming";
        return (
          <li key={s.id} className={horizontal ? "min-w-max flex-1" : ""}>
            <button type="button" disabled={!clickable} onClick={() => onSelect?.(s.id)}
              aria-current={s.state === "current" ? "step" : undefined}
              className={`flex w-full items-start gap-3 ${horizontal ? "border-b-2" : "border-l-2"} px-3 py-2 text-left text-sm ${
                s.state === "current" ? "border-accent bg-accent-soft text-ink" : s.state === "complete" ? "border-passed text-ink" : "border-concrete-200 text-ink-2"
              } ${clickable ? "hover:bg-paper-2" : "cursor-default"}`}>
              <span className="font-mono text-xs" aria-hidden>{String(i + 1).padStart(2, "0")} {mark[s.state]}</span>
              <span>
                <span className="block font-medium">{s.label}</span>
                {s.hint && <span className="block text-xs text-ink-2">{s.hint}</span>}
                <span className="sr-only">({s.state})</span>
              </span>
            </button>
          </li>
        );
      })}
    </ol>
  );
}

/* ---------- Tooltip (hover and focus) ---------- */
export function Tooltip({ content, children }: { content: ReactNode; children: ReactNode }) {
  const id = useId();
  return (
    <span className="group relative inline-flex" aria-describedby={id}>
      {children}
      <span role="tooltip" id={id}
        className="pointer-events-none absolute bottom-full left-1/2 z-30 mb-2 hidden w-max max-w-64 -translate-x-1/2 bg-ink px-2 py-1 text-xs text-paper group-focus-within:block group-hover:block">
        {content}
      </span>
    </span>
  );
}

/* ---------- Dialog and Drawer (native <dialog>: focus handling and Esc for free) ---------- */
function useModal(open: boolean, onClose: () => void) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);
  useEffect(() => {
    const d = ref.current;
    d?.addEventListener("close", onClose);
    return () => d?.removeEventListener("close", onClose);
  }, [onClose]);
  return ref;
}

export function Dialog({ open, onClose, title, children }: { open: boolean; onClose: () => void; title: string; children: ReactNode }) {
  const ref = useModal(open, onClose);
  return (
    <dialog ref={ref} aria-label={title} className="m-auto w-[min(560px,92vw)] border border-ink bg-paper p-0 text-ink">
      <header className="flex items-center justify-between border-b border-concrete-200 px-4 py-3">
        <h2 className="font-display font-semibold">{title}</h2>
        <button type="button" onClick={onClose} className="font-mono text-xs underline">Close</button>
      </header>
      <div className="p-4">{children}</div>
    </dialog>
  );
}

export function Drawer({ open, onClose, title, children, side = "right" }: {
  open: boolean; onClose: () => void; title: string; children: ReactNode; side?: "left" | "right";
}) {
  const ref = useModal(open, onClose);
  return (
    <dialog ref={ref} aria-label={title}
      className={`fixed top-0 m-0 h-dvh max-h-none w-[min(420px,90vw)] border-concrete-200 bg-paper p-0 text-ink ${side === "right" ? "left-auto right-0 border-l" : "left-0 border-r"}`}>
      <header className="flex items-center justify-between border-b border-concrete-200 px-4 py-3">
        <h2 className="font-display font-semibold">{title}</h2>
        <button type="button" onClick={onClose} className="font-mono text-xs underline">Close</button>
      </header>
      <div className="overflow-y-auto p-4">{children}</div>
    </dialog>
  );
}