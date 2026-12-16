"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { Drawer } from "@/components/ui/interactive";
import { DataModeChip, GateChip } from "./StatusChips";
import { Logo } from "./Logo";
import { AUTH_ENABLED, GITHUB_URL, isActive, NAV } from "@/lib/site";

export function TopNav() {
  const path = usePathname();
  const [open, setOpen] = useState(false);
  const [compact, setCompact] = useState(false);

  useEffect(() => {
    const onScroll = () => setCompact(window.scrollY > 12);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  const links = (vertical: boolean) =>
    NAV.map((l) => {
      const active = isActive(path, l.href);
      return (
        <Link key={l.href} href={l.href} aria-current={active ? "page" : undefined} onClick={() => setOpen(false)}
          className={vertical
            ? `border-l-2 px-3 py-2 text-sm ${active ? "border-accent bg-accent-soft text-ink" : "border-transparent text-ink-2"}`
            : `relative whitespace-nowrap px-1 py-1 text-sm ${active ? "text-ink after:absolute after:inset-x-1 after:-bottom-[9px] after:h-0.5 after:bg-accent" : "text-ink-2 hover:text-ink"}`}>
          {l.label}
        </Link>
      );
    });

  const right = (
    <>
      <DataModeChip />
      {GITHUB_URL && <a href={GITHUB_URL} className="font-mono text-xs text-ink-2 underline hover:text-ink">GitHub</a>}
      {AUTH_ENABLED && <Link href="/login" className="border border-ink px-3 py-1 text-xs">Sign in</Link>}
    </>
  );

  return (
    <header className={`no-print sticky top-0 z-40 border-b border-concrete-200 bg-paper/90 backdrop-blur transition-[padding] ${compact ? "py-1.5" : "py-3"}`}>
      <nav aria-label="Main" className="mx-auto flex max-w-[1440px] items-center gap-6 px-4 lg:px-6">
        <Logo compact={compact} />
        <div className="hidden flex-1 items-center gap-4 xl:flex">{links(false)}</div>
        <div className="ml-auto hidden items-center gap-3 xl:flex">{right}</div>
        <button type="button" className="ml-auto border border-ink px-3 py-1 font-mono text-xs xl:hidden" aria-expanded={open}
          aria-haspopup="dialog" onClick={() => setOpen(true)}>
          Menu
        </button>
      </nav>
      <Drawer open={open} onClose={() => setOpen(false)} title="Navigation" side="left">
        <div className="flex flex-col gap-1">{links(true)}</div>
        <div className="mt-6 flex flex-col items-start gap-3">
          {right}
          <GateChip />
        </div>
      </Drawer>
    </header>
  );
}
