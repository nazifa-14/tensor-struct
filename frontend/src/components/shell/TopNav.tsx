"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Drawer } from "@/components/ui/interactive";
import { api, DEMO_MODE, useData } from "@/lib/api";
import { AUTH_ENABLED, GITHUB_URL, isActive, NAV } from "@/lib/site";
import { CommandPalette } from "./CommandPalette";
import { Icon } from "./icons";
import { Logo } from "./Logo";

const STATUS_STYLE: Record<string, string> = {
  passed: "bg-passed border-passed", partial: "bg-partial border-partial", pending: "bg-transparent border-pending",
  unverified: "bg-transparent border-unverified", failed: "bg-failed border-failed",
};

/** G1–G4 as four squares: filled = passed, hollow = pending; the label carries the words. */
function GateDots() {
  const gates = useData("gates", api.gates);
  const list = gates.data?.gates ?? [];
  const label = list.length ? list.map((g) => `${g.id} ${g.status}`).join(", ") : "Gate status loading";
  return (
    <Link href="/validation" title={label} aria-label={`Validation gates: ${label}`}
      className="flex items-center gap-1.5 border border-concrete-200 bg-surface px-2 py-1 hover:border-ink">
      <span className="font-mono text-[10px] uppercase tracking-wide text-ink-2">Gates</span>
      {(list.length ? list : [0, 1, 2, 3].map((i) => ({ id: `G${i + 1}`, status: "pending" }))).map((g) => (
        <span key={g.id} className={`h-2.5 w-2.5 border ${STATUS_STYLE[g.status] ?? STATUS_STYLE.pending}`} aria-hidden />
      ))}
    </Link>
  );
}

export function TopNav() {
  const path = usePathname();
  const [drawer, setDrawer] = useState(false);
  const [palette, setPalette] = useState(false);
  const [learn, setLearn] = useState(false);
  const [scrolled, setScrolled] = useState(0);
  const learnRef = useRef<HTMLDivElement>(null);
  const primary = NAV.filter((n) => n.primary);
  const secondary = NAV.filter((n) => !n.primary && n.href !== "/analyze");

  useEffect(() => {
    const onScroll = () => {
      const max = document.documentElement.scrollHeight - window.innerHeight;
      setScrolled(max > 0 ? window.scrollY / max : 0);
    };
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setPalette(true); }
      if (e.key === "Escape") setLearn(false);
    };
    const onClick = (e: MouseEvent) => { if (!learnRef.current?.contains(e.target as Node)) setLearn(false); };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("keydown", onKey);
    window.addEventListener("click", onClick);
    return () => { window.removeEventListener("scroll", onScroll); window.removeEventListener("keydown", onKey); window.removeEventListener("click", onClick); };
  }, []);
  useEffect(() => { setLearn(false); setDrawer(false); }, [path]);

  const compact = scrolled > 0.002;
  const learnActive = secondary.some((n) => isActive(path, n.href));

  return (
    <header className={`no-print sticky top-0 z-40 border-b transition-[padding,background-color,border-color] ${compact ? "border-concrete-200 bg-paper/85 py-1.5 backdrop-blur-md" : "border-transparent bg-paper py-3"}`}>
      <nav aria-label="Main" className="mx-auto flex max-w-[1440px] items-center gap-4 px-4 lg:px-6">
        <Logo compact={compact} />
        <span className="hidden border border-steel px-1.5 py-0.5 font-mono text-[10px] uppercase tracking-wide text-steel sm:inline">
          {DEMO_MODE ? "Demo" : "Live"}
        </span>

        <div className="ml-4 hidden items-center gap-1 lg:flex">
          {primary.map((l) => {
            const active = isActive(path, l.href);
            return (
              <Link key={l.href} href={l.href} aria-current={active ? "page" : undefined}
                className={`group relative flex items-center gap-1.5 px-2.5 py-1.5 text-sm transition-colors ${active ? "text-ink" : "text-ink-2 hover:text-ink"}`}>
                <Icon name={l.icon} className={active ? "text-accent" : "text-concrete-600 group-hover:text-ink"} />
                {l.label}
                <span className={`absolute inset-x-2.5 -bottom-[3px] h-0.5 origin-left bg-accent transition-transform duration-300 ${active ? "scale-x-100" : "scale-x-0 group-hover:scale-x-50"}`} />
              </Link>
            );
          })}
          <div ref={learnRef} className="relative">
            <button type="button" aria-expanded={learn} aria-haspopup="true" onClick={() => setLearn((v) => !v)}
              className={`flex items-center gap-1 px-2.5 py-1.5 text-sm ${learnActive ? "text-ink" : "text-ink-2 hover:text-ink"}`}>
              Learn <Icon name="chevron" size={14} className={`transition-transform ${learn ? "rotate-180" : ""}`} />
            </button>
            {learn && (
              <div className="absolute left-0 top-full mt-2 w-80 border border-ink bg-paper p-1 shadow-[0_16px_40px_rgb(27_31_35/0.18)]">
                {secondary.map((l) => (
                  <Link key={l.href} href={l.href} aria-current={isActive(path, l.href) ? "page" : undefined}
                    className={`flex items-start gap-3 px-3 py-2.5 hover:bg-paper-2 ${isActive(path, l.href) ? "bg-accent-soft" : ""}`}>
                    <Icon name={l.icon} size={18} className="mt-0.5 text-accent" />
                    <span><span className="block text-sm font-medium">{l.label}</span><span className="block text-xs text-ink-2">{l.desc}</span></span>
                  </Link>
                ))}
              </div>
            )}
          </div>
        </div>

        <div className="ml-auto flex items-center gap-2">
          <button type="button" onClick={() => setPalette(true)} aria-label="Search pages and runs (Ctrl+K)"
            className="flex items-center gap-2 border border-concrete-200 bg-surface px-2 py-1 text-ink-2 hover:border-ink hover:text-ink">
            <Icon name="search" />
            <span className="hidden text-xs xl:inline">Search</span>
            <kbd className="hidden border border-concrete-400 px-1 font-mono text-[10px] xl:inline">Ctrl K</kbd>
          </button>
          <span className="hidden md:block"><GateDots /></span>
          {GITHUB_URL && <a href={GITHUB_URL} aria-label="GitHub repository" className="hidden p-1 text-ink-2 hover:text-ink md:block"><Icon name="github" size={18} /></a>}
          {AUTH_ENABLED && <Link href="/login" className="hidden text-sm text-ink-2 hover:text-ink md:block">Sign in</Link>}
          <Link href="/analyze" aria-current={isActive(path, "/analyze") ? "page" : undefined}
            className="chamfer hidden items-center gap-1.5 bg-accent px-3.5 py-2 text-sm font-medium text-white transition-colors hover:bg-accent-strong sm:flex">
            <Icon name="plus" /> New analysis
          </Link>
          <button type="button" className="border border-ink p-1.5 lg:hidden" aria-label="Open navigation" aria-expanded={drawer} onClick={() => setDrawer(true)}>
            <Icon name="menu" size={18} />
          </button>
        </div>
      </nav>
      <span className="absolute bottom-0 left-0 h-px bg-accent" style={{ width: `${scrolled * 100}%` }} aria-hidden />

      <Drawer open={drawer} onClose={() => setDrawer(false)} title="Navigation" side="left">
        <Link href="/analyze" className="chamfer mb-4 flex items-center justify-center gap-1.5 bg-accent px-3 py-2.5 text-sm font-medium text-white">
          <Icon name="plus" /> New analysis
        </Link>
        {(["workspace", "evidence", "learn"] as const).map((g) => (
          <div key={g} className="mb-4">
            <p className="px-3 font-mono text-[10px] uppercase tracking-widest text-concrete-600">{g}</p>
            {NAV.filter((n) => n.group === g).map((l) => (
              <Link key={l.href} href={l.href} aria-current={isActive(path, l.href) ? "page" : undefined}
                className={`flex items-center gap-3 border-l-2 px-3 py-2 text-sm ${isActive(path, l.href) ? "border-accent bg-accent-soft" : "border-transparent text-ink-2"}`}>
                <Icon name={l.icon} className="text-accent" /> {l.label}
              </Link>
            ))}
          </div>
        ))}
        <div className="flex flex-col items-start gap-3 px-3">
          <GateDots />
          <button type="button" className="flex items-center gap-2 text-sm text-ink-2" onClick={() => { setDrawer(false); setPalette(true); }}>
            <Icon name="search" /> Search pages and runs
          </button>
          {GITHUB_URL && <a href={GITHUB_URL} className="text-sm underline">GitHub</a>}
          {AUTH_ENABLED && <Link href="/login" className="text-sm underline">Sign in</Link>}
        </div>
      </Drawer>
      <CommandPalette open={palette} onClose={() => setPalette(false)} />
    </header>
  );
}
