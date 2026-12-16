"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { api, DEMO_MODE, useData } from "@/lib/api";
import { gateSummary } from "./GatePanel";

const LINKS = [
  { href: "/runs", label: "Runs" },
  { href: "/validation", label: "Validation" },
  { href: "/methodology", label: "Methodology" },
];

export function Logo() {
  return (
    <Link href="/" className="flex items-center gap-2 font-display text-lg font-semibold tracking-tight">
      {/* cement droplet inside a section-cut square */}
      <svg width="26" height="26" viewBox="0 0 26 26" aria-hidden>
        <rect x="1" y="1" width="24" height="24" fill="none" stroke="var(--color-ink)" />
        <path d="M13 5 C13 5 7 12.5 7 16 a6 6 0 0 0 12 0 C19 12.5 13 5 13 5Z" fill="var(--color-accent)" />
      </svg>
      tensor-struct
    </Link>
  );
}

export function Nav() {
  const path = usePathname();
  const [open, setOpen] = useState(false);
  const gates = useData("gates", api.gates);

  const links = LINKS.map((l) => {
    const active = path === l.href || path.startsWith(`${l.href}/`);
    return (
      <Link key={l.href} href={l.href} aria-current={active ? "page" : undefined} onClick={() => setOpen(false)}
        className={`border-b-2 px-1 py-1 text-sm ${active ? "border-accent text-ink" : "border-transparent text-ink-2 hover:border-concrete-400"}`}>
        {l.label}
      </Link>
    );
  });

  const status = (
    <Link href="/validation" className="flex flex-wrap items-center gap-2 font-mono text-[11px] text-ink-2">
      <span className="border border-steel px-2 py-0.5 uppercase text-steel">
        {DEMO_MODE ? "Demo · precomputed runs" : "Live"}
      </span>
      {gates.data && <span>Gates: {gateSummary(gates.data)}</span>}
    </Link>
  );

  return (
    <header className="sticky top-0 z-20 border-b border-concrete-200 bg-paper/95 backdrop-blur">
      <nav aria-label="Main" className="mx-auto flex max-w-7xl items-center justify-between gap-6 px-4 py-3">
        <Logo />
        <div className="hidden flex-1 items-center gap-6 md:flex">{links}</div>
        <div className="hidden md:block">{status}</div>
        <button className="border border-ink px-2 py-1 font-mono text-xs md:hidden" aria-expanded={open}
          aria-controls="mobile-menu" onClick={() => setOpen(!open)}>
          {open ? "Close" : "Menu"}
        </button>
      </nav>
      {open && (
        <div id="mobile-menu" className="flex flex-col gap-3 border-t border-concrete-200 px-4 py-4 md:hidden">
          {links}
          {status}
        </div>
      )}
    </header>
  );
}
