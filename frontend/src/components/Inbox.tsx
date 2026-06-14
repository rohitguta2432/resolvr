import type { InboxItem } from "../lib/types";

function timeAgo(iso: string): string {
  const d = new Date(iso).getTime();
  const s = Math.floor((Date.now() - d) / 1000);
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)}m ago`;
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`;
  return `${Math.floor(s / 86400)}d ago`;
}

export default function Inbox({
  items,
  activeId,
  onSelect,
}: {
  items: InboxItem[];
  activeId: string | null;
  onSelect: (id: string) => void;
}) {
  return (
    <section className="flex h-full flex-col rounded-2xl border border-slate-800 bg-slate-900/60 shadow-xl">
      <div className="flex items-center justify-between border-b border-slate-800 px-4 py-3">
        <h2 className="text-sm font-semibold text-slate-200">Inbox</h2>
        <span className="text-xs text-slate-500">{items.length}</span>
      </div>
      <div className="flex-1 overflow-y-auto">
        {items.length === 0 && <p className="p-4 text-xs text-slate-500">No tickets yet.</p>}
        <ul>
          {items.map((t) => {
            const esc = t.action === "escalate";
            return (
              <li key={t.id}>
                <button
                  onClick={() => onSelect(t.id)}
                  className={`w-full border-b border-slate-800/60 px-4 py-3 text-left transition hover:bg-slate-800/40 ${
                    t.id === activeId ? "bg-slate-800/60" : ""
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate text-sm text-slate-200">{t.subject}</span>
                    {t.action && (
                      <span
                        className="shrink-0 rounded-full px-2 py-0.5 text-[10px] font-semibold"
                        style={
                          esc
                            ? { background: "rgba(251,191,36,0.15)", color: "#fcd34d" }
                            : { background: "rgba(52,211,153,0.15)", color: "#6ee7b7" }
                        }
                      >
                        {esc ? "escalated" : "resolved"}
                      </span>
                    )}
                  </div>
                  <div className="mt-1 flex items-center gap-2 text-[11px] text-slate-500">
                    {t.category && <span>{t.category}</span>}
                    <span>·</span>
                    <span>{timeAgo(t.created_at)}</span>
                  </div>
                </button>
              </li>
            );
          })}
        </ul>
      </div>
    </section>
  );
}
