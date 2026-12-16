"use client";
import Link from "next/link";
import { api, useData } from "@/lib/api";

export function Footer() {
  const gates = useData("gates", api.gates);
  const snap = gates.data?.snapshot;
  return (
    <footer className="mt-16 border-t border-concrete-200 bg-paper-2">
      <div className="mx-auto grid max-w-7xl gap-6 px-4 py-8 text-sm text-ink-2 md:grid-cols-3">
        <p>
          <strong className="text-ink">Decision support, not certification.</strong> Results come from a simplified,
          not yet independently validated model run on synthetic weather. They do not guarantee savings or comfort.
        </p>
        <ul className="space-y-1">
          <li><Link className="underline" href="/methodology#limitations">Limitations</Link></li>
          <li><Link className="underline" href="/validation">Validation status</Link></li>
          <li><Link className="underline" href="/methodology">Methodology</Link></li>
        </ul>
        <p className="font-mono text-xs">
          frontend v0.1.0
          <br />
          data snapshot: {snap ? `${snap.commit}${snap.dirty ? " (uncommitted changes)" : ""}` : "…"}
          <br />
          evaluated: {snap?.evaluated_at ?? "…"}
          <br />
          License: not yet chosen
        </p>
      </div>
    </footer>
  );
}
