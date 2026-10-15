import { useCallback, useEffect, useState } from "react";
import HealthBadge from "./components/HealthBadge";
import Inbox from "./components/Inbox";
import KBManager from "./components/KBManager";
import NewTicket from "./components/NewTicket";
import ResolutionView from "./components/ResolutionView";
import { api } from "./lib/api";
import type { InboxItem, Resolution, StoredResolution } from "./lib/types";

type Tab = "resolve" | "kb";

function storedToResolution(s: StoredResolution): Resolution {
  return {
    ticket_id: s.ticket_id,
    classification: {
      category: s.category,
      intent: s.intent,
      sentiment: s.sentiment,
      priority: s.priority,
    },
    sources: s.sources,
    decision: { action: s.action, reason: s.decision_reason, confidence: s.confidence },
    reply: s.reply,
    routing_note: s.routing_note,
    backend: s.backend,
    trace: s.trace,
    latency_ms: s.latency_ms,
    created_at: s.created_at,
  };
}

export default function App() {
  const [inbox, setInbox] = useState<InboxItem[]>([]);
  const [current, setCurrent] = useState<Resolution | null>(null);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("resolve");

  const refreshInbox = useCallback(() => {
    api.inbox().then(setInbox).catch(() => {});
  }, []);

  useEffect(() => {
    refreshInbox();
  }, [refreshInbox]);

  function onResolved(r: Resolution) {
    setCurrent(r);
    setActiveId(r.ticket_id);
    refreshInbox();
  }

  async function onSelect(id: string) {
    setActiveId(id);
    try {
      const detail = await api.ticket(id);
      if (detail.resolution) setCurrent(storedToResolution(detail.resolution));
    } catch {
      /* ignore */
    }
  }

  return (
    <div className="mx-auto min-h-full max-w-7xl px-4 py-6">
      {/* Header */}
      <header className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-violet-600 text-lg font-bold text-white shadow-lg">
            R
          </div>
          <div>
            <h1 className="text-lg font-semibold text-slate-100">Resolvr</h1>
            <p className="text-xs text-slate-500">Autonomous support resolution · local Ollama + cloud fallback</p>
          </div>
        </div>
        <div className="flex items-center gap-3">
          <nav className="flex rounded-lg border border-slate-800 bg-slate-900/60 p-0.5 text-xs">
            {(["resolve", "kb"] as Tab[]).map((t) => (
              <button
                key={t}
                onClick={() => setTab(t)}
                className={`rounded-md px-3 py-1.5 font-medium transition ${
                  tab === t ? "bg-indigo-500 text-white" : "text-slate-400 hover:text-slate-200"
                }`}
              >
                {t === "resolve" ? "Resolve" : "Knowledge base"}
              </button>
            ))}
          </nav>
          <HealthBadge />
        </div>
      </header>

      {tab === "resolve" ? (
        /* Layout: inbox sidebar + main */
        <div className="grid gap-5 lg:grid-cols-[300px_1fr]">
          <div className="h-[600px] lg:h-auto">
            <Inbox items={inbox} activeId={activeId} onSelect={onSelect} />
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <NewTicket onResolved={onResolved} />
            {current ? (
              <ResolutionView res={current} />
            ) : (
              <section className="flex items-center justify-center rounded-2xl border border-dashed border-slate-800 bg-slate-900/30 p-8 text-center text-sm text-slate-500">
                Submit a ticket and the agent's resolution appears here — classification, grounded reply,
                decision, and the backend that produced it.
              </section>
            )}
          </div>
        </div>
      ) : (
        <div className="mx-auto max-w-3xl">
          <KBManager />
        </div>
      )}

      <footer className="mt-8 text-center text-xs text-slate-600">
        Resolvr · classify → retrieve → decide → draft · replies grounded in the knowledge base
      </footer>
    </div>
  );
}
