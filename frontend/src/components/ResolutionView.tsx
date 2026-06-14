import { useState } from "react";
import type { Resolution } from "../lib/types";

function Pill({ children, tone = "slate" }: { children: React.ReactNode; tone?: string }) {
  const tones: Record<string, string> = {
    slate: "border-slate-700 bg-slate-800/60 text-slate-300",
    urgent: "border-rose-500/40 bg-rose-500/10 text-rose-300",
    high: "border-orange-500/40 bg-orange-500/10 text-orange-300",
    medium: "border-amber-500/40 bg-amber-500/10 text-amber-300",
    low: "border-slate-600 bg-slate-800/60 text-slate-400",
  };
  return (
    <span className={`rounded-full border px-2.5 py-0.5 text-xs ${tones[tone] || tones.slate}`}>{children}</span>
  );
}

export default function ResolutionView({ res }: { res: Resolution }) {
  const [traceOpen, setTraceOpen] = useState(false);
  const escalated = res.decision.action === "escalate";

  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5 shadow-xl">
      {/* Decision banner */}
      <div
        className="mb-4 flex flex-wrap items-center gap-3 rounded-xl border p-4"
        style={
          escalated
            ? { borderColor: "rgba(251,191,36,0.4)", background: "rgba(251,191,36,0.08)" }
            : { borderColor: "rgba(52,211,153,0.4)", background: "rgba(52,211,153,0.08)" }
        }
      >
        <span
          className="rounded-full px-3 py-1 text-xs font-bold tracking-wide text-slate-950"
          style={{ background: escalated ? "#fbbf24" : "#34d399" }}
        >
          {escalated ? "ESCALATE" : "AUTO-RESOLVE"}
        </span>
        <span className="flex-1 text-sm text-slate-200">{res.decision.reason}</span>
        <span className="font-mono text-xs text-slate-400">{Math.round(res.decision.confidence * 100)}% conf</span>
      </div>

      {/* Classification pills */}
      <div className="mb-4 flex flex-wrap gap-2">
        <Pill>{res.classification.category}</Pill>
        <Pill tone={res.classification.priority}>{res.classification.priority} priority</Pill>
        <Pill>{res.classification.sentiment}</Pill>
      </div>

      {/* Reply card */}
      <div className="mb-4 overflow-hidden rounded-xl border border-slate-800">
        <div className="flex items-center justify-between border-b border-slate-800 bg-slate-950/50 px-4 py-2">
          <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
            {escalated ? "Holding reply to customer" : "Drafted reply"}
          </span>
          <span
            className="rounded-full bg-indigo-500/15 px-2.5 py-0.5 font-mono text-[11px] text-indigo-300"
            title="Which backend produced this reply"
          >
            {res.backend}
          </span>
        </div>
        <p className="whitespace-pre-wrap px-4 py-3 text-sm leading-relaxed text-slate-100">{res.reply}</p>
      </div>

      {/* Routing note */}
      {res.routing_note && (
        <p className="mb-4 rounded-lg border-l-2 border-amber-400 bg-slate-950/40 px-3 py-2 text-xs text-slate-300">
          <span className="font-semibold text-amber-300">Internal:</span> {res.routing_note}
        </p>
      )}

      {/* Sources */}
      {res.sources.length > 0 && (
        <div className="mb-4">
          <p className="mb-2 text-[11px] uppercase tracking-widest text-slate-500">Grounded in</p>
          <ul className="space-y-1.5">
            {res.sources.map((s) => (
              <li key={s.id} className="flex items-center gap-3 text-sm text-slate-300">
                <code className="text-xs text-indigo-300">{s.id}</code>
                <span className="flex-1 truncate text-slate-400">{s.title}</span>
                <span className="font-mono text-xs text-slate-500">{Math.round(s.score * 100)}%</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Trace */}
      <button
        onClick={() => setTraceOpen((v) => !v)}
        className="text-xs text-slate-500 transition hover:text-slate-300"
      >
        {traceOpen ? "▾" : "▸"} Tool trace · {res.latency_ms} ms
      </button>
      {traceOpen && (
        <ol className="mt-2 space-y-1 border-l border-slate-800 pl-4">
          {res.trace.map((t, i) => (
            <li key={i} className="font-mono text-xs text-slate-400">
              {t}
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
