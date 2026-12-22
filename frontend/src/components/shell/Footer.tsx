"use client";
import Link from "next/link";
import { api, useData } from "@/lib/api";
import { GITHUB_URL, POSITIONING, VERSION } from "@/lib/site";
import { Logo } from "./Logo";

export function Footer() {
  const gates = useData("gates", api.gates);
  const snap = gates.data?.snapshot;
  return (
    <footer className="no-print border-t border-concrete-200 bg-paper-2">
      <div className="mx-auto grid max-w-page gap-8 px-4 py-10 text-sm text-ink-2 md:grid-cols-12">
        <div className="md:col-span-5">
          <Logo />
          <p className="mt-3"><strong className="text-ink">Positioning.</strong> {POSITIONING}</p>
        </div>
        <ul className="space-y-1 md:col-span-3">
          <li><Link className="underline" href="/methodology#limitations">Limitations</Link></li>
          <li><Link className="underline" href="/validation">Validation status</Link></li>
          <li><Link className="underline" href="/catalog">Catalog and sources</Link></li>
          <li><Link className="underline" href="/about">About and licenses</Link></li>
          {GITHUB_URL && <li><a className="underline" href={GITHUB_URL}>GitHub</a></li>}
        </ul>
        <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 font-mono text-xs md:col-span-4">
          <dt className="text-concrete-600">frontend</dt><dd>v{VERSION}</dd>
          <dt className="text-concrete-600">data commit</dt>
          <dd>{snap ? `${snap.commit}${snap.dirty ? " (uncommitted changes)" : ""}` : "…"}</dd>
          <dt className="text-concrete-600">gates evaluated</dt><dd>{snap?.evaluated_at ?? "…"}</dd>
          <dt className="text-concrete-600">license</dt><dd>not yet chosen</dd>
        </dl>
      </div>
    </footer>
  );
}
