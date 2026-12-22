"use client";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Badge, Button } from "@/components/ui/primitives";
import { api, DEMO_MODE, useData, type Answer } from "@/lib/api";

/** Chat over one stored run. Every answer comes from tools over the run and is validated before display. */
export function AssistantPanel({ runId }: { runId: string }) {
  const suggested = useData(`suggested:${runId}`, () => api.suggested(runId));
  const [thread, setThread] = useState<Answer[]>([]);
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { end.current?.scrollIntoView({ block: "nearest" }); }, [thread]);

  const ask = async (question: string) => {
    if (!question.trim() || busy) return;
    setBusy(true);
    setError(null);
    try {
      const a = await api.ask(runId, question.trim());
      setThread((t) => [...t, a]);
      setQ("");
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };
  const submit = (e: FormEvent) => { e.preventDefault(); ask(q); };

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap gap-1.5">
        {(suggested.data?.answers ?? []).map((a) => (
          <button key={a.question} type="button" onClick={() => ask(a.question)} disabled={busy}
            className="border border-concrete-400 px-2 py-1 text-xs text-ink-2 hover:border-accent hover:text-ink disabled:opacity-50">
            {a.question}
          </button>
        ))}
      </div>
      <div className="flex max-h-96 flex-col gap-3 overflow-y-auto" aria-live="polite">
        {thread.map((a, i) => (
          <div key={i} className="flex flex-col gap-1.5">
            <p className="self-end bg-ink px-3 py-1.5 text-sm text-paper">{a.question}</p>
            <div className="border border-concrete-200 bg-surface p-3 text-sm">
              <p className="whitespace-pre-line">{a.text}</p>
              <div className="mt-2 flex flex-wrap items-center gap-1.5">
                <Badge tone={a.validated ? "passed" : "failed"}>{a.validated ? "■ grounded" : "✕ not validated"}</Badge>
                <Badge>{a.engine.startsWith("llm:") ? `Gemini (${a.engine.slice(4)})` : DEMO_MODE ? "precomputed" : "rule-based"}</Badge>
                {a.fallback_reason && <Badge tone="warn" title={a.fallback_reason}>fallback used</Badge>}
                {a.claims.length > 0 && (
                  <details className="text-[11px] text-ink-2">
                    <summary className="cursor-pointer">{a.claims.length} cited values</summary>
                    <ul className="mt-1 font-mono">
                      {a.claims.map((c, j) => <li key={j}>{c.value} ← {c.field_path}</li>)}
                    </ul>
                  </details>
                )}
              </div>
            </div>
          </div>
        ))}
        <div ref={end} />
      </div>
      <form onSubmit={submit} className="flex gap-2">
        <label className="sr-only" htmlFor={`ask-${runId}`}>Ask about this run</label>
        <input id={`ask-${runId}`} value={q} onChange={(e) => setQ(e.target.value)} maxLength={2000} placeholder="Ask about this run…"
          className="min-w-0 flex-1 border border-concrete-400 bg-paper px-2 py-1.5 text-sm" />
        <Button type="submit" variant="primary" size="sm" disabled={busy || !q.trim()}>{busy ? "…" : "Ask"}</Button>
      </form>
      {error && <p role="alert" className="text-sm text-failed">{error}</p>}
      <p className="text-xs text-ink-2">
        Answers only use values returned by tools over run {runId}; each number is checked before it is shown. It explains results, it does not replace an engineer.
      </p>
    </div>
  );
}
