import { useEffect, useState } from "react";
import { api } from "../lib/api";
import type { Health } from "../lib/types";

export default function HealthBadge() {
  const [health, setHealth] = useState<Health | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    api.health().then(setHealth).catch(() => setFailed(true));
  }, []);

  if (failed) {
    return (
      <span className="flex items-center gap-2 rounded-full border border-rose-500/30 bg-rose-500/10 px-3 py-1.5 text-xs text-rose-300">
        <span className="h-2 w-2 rounded-full bg-rose-400" />
        backend offline
      </span>
    );
  }
  if (!health) {
    return <span className="text-xs text-slate-500">checking…</span>;
  }

  const ok = health.ollama_reachable;
  return (
    <span
      className="flex items-center gap-2 rounded-full border px-3 py-1.5 text-xs"
      style={{
        borderColor: ok ? "rgba(52,211,153,0.3)" : "rgba(251,191,36,0.3)",
        background: ok ? "rgba(52,211,153,0.1)" : "rgba(251,191,36,0.1)",
        color: ok ? "#6ee7b7" : "#fcd34d",
      }}
      title={`embed: ${health.embed_model} · ${health.kb_indexed} KB articles indexed${
        health.cloud_api_enabled ? " · cloud API fallback on" : ""
      }`}
    >
      <span
        className="h-2 w-2 rounded-full"
        style={{ background: ok ? "#34d399" : "#fbbf24", boxShadow: ok ? "0 0 8px #34d399" : "none" }}
      />
      {ok ? `Ollama · ${health.generation_model}` : "Ollama unreachable"}
    </span>
  );
}
