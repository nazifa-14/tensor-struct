"use client";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import { api, useData } from "@/lib/api";
import { NAV } from "@/lib/site";
import { Icon, type IconName } from "./icons";

type Command = { id: string; label: string; hint: string; href: string; icon: IconName };

const ACTIONS: Command[] = [
  { id: "new", label: "New analysis", hint: "Upload, trace or enter dimensions", href: "/analyze", icon: "plus" },
  { id: "sample", label: "Try the sample building", hint: "Pre-traced apartment, one click", href: "/analyze?sample=1", icon: "cube" },
  ...NAV.filter((n) => n.href !== "/analyze").map((n) => ({ id: n.href, label: n.label, hint: n.desc, href: n.href, icon: n.icon })),
  { id: "design", label: "Design system", hint: "Tokens and components", href: "/design", icon: "layers" },
];

/** Ctrl+K / ⌘K: jump to any page, stored run, report or assistant. */
export function CommandPalette({ open, onClose }: { open: boolean; onClose: () => void }) {
  const router = useRouter();
  const dialog = useRef<HTMLDialogElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const [q, setQ] = useState("");
  const [active, setActive] = useState(0);
  const runs = useData("runs", api.runs); // prefetched so results are ready the moment the palette opens

  useEffect(() => {
    const d = dialog.current;
    if (!d) return;
    if (open && !d.open) { d.showModal(); setQ(""); setActive(0); setTimeout(() => input.current?.focus(), 0); }
    if (!open && d.open) d.close();
  }, [open]);

  const commands = useMemo(() => {
    const runCmds = (runs.data ?? []).flatMap((r) => [
      { id: `run-${r.run_id}`, label: r.name, hint: `Findings · ${r.run_id}`, href: `/runs/${r.run_id}`, icon: "runs" as IconName },
      { id: `ask-${r.run_id}`, label: `Ask about ${r.name}`, hint: "Engineering assistant", href: `/runs/${r.run_id}#assistant`, icon: "chat" as IconName },
      { id: `rep-${r.run_id}`, label: `Report: ${r.name}`, hint: "Printable report and action plan", href: `/reports/${r.run_id}`, icon: "report" as IconName },
    ]);
    const words = q.toLowerCase().split(/\s+/).filter(Boolean);
    return [...ACTIONS, ...runCmds].filter((c) => words.every((w) => `${c.label} ${c.hint}`.toLowerCase().includes(w))).slice(0, 12);
  }, [q, runs.data]);

  const go = (c: Command | undefined) => {
    if (!c) return;
    onClose();
    router.push(c.href);
  };

  return (
    <dialog ref={dialog} onClose={onClose} aria-label="Command palette"
      className="m-auto mt-[12vh] w-[min(620px,92vw)] border border-ink bg-paper p-0 text-ink shadow-[0_24px_64px_rgb(27_31_35/0.25)]"
      onClick={(e) => e.target === dialog.current && onClose()}>
      <div className="flex items-center gap-2 border-b border-concrete-200 px-3">
        <Icon name="search" className="text-concrete-600" />
        <input ref={input} value={q} onChange={(e) => { setQ(e.target.value); setActive(0); }} placeholder="Go to a page, run, report or assistant…"
          role="combobox" aria-expanded aria-controls="palette-list" aria-activedescendant={commands[active] ? `cmd-${commands[active].id}` : undefined}
          className="min-w-0 flex-1 bg-transparent py-3 text-base outline-none"
          onKeyDown={(e) => {
            if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => Math.min(commands.length - 1, a + 1)); }
            if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(0, a - 1)); }
            if (e.key === "Enter") { e.preventDefault(); go(commands[active]); }
          }} />
        <kbd className="border border-concrete-400 px-1.5 font-mono text-[10px] text-concrete-600">Esc</kbd>
      </div>
      <ul id="palette-list" role="listbox" className="max-h-[50vh] overflow-y-auto p-1">
        {commands.map((c, i) => (
          <li key={c.id} id={`cmd-${c.id}`} role="option" aria-selected={i === active}
            onMouseEnter={() => setActive(i)} onClick={() => go(c)}
            className={`flex cursor-pointer items-center gap-3 px-3 py-2 ${i === active ? "bg-accent-soft" : ""}`}>
            <span className={i === active ? "text-accent" : "text-concrete-600"}><Icon name={c.icon} /></span>
            <span className="min-w-0 flex-1">
              <span className="block truncate text-sm">{c.label}</span>
              <span className="block truncate font-mono text-[11px] text-ink-2">{c.hint}</span>
            </span>
            {i === active && <Icon name="arrow" className="text-accent" />}
          </li>
        ))}
        {commands.length === 0 && <li className="px-3 py-6 text-center text-sm text-ink-2">Nothing matches “{q}”.</li>}
      </ul>
    </dialog>
  );
}
