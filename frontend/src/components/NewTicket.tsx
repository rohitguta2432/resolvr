import { useState } from "react";
import { api } from "../lib/api";
import type { CustomerTier, Resolution, TicketInput } from "../lib/types";

interface Preset {
  id: string;
  label: string;
  subject: string;
  body: string;
  tier: CustomerTier;
}

const PRESETS: Preset[] = [
  {
    id: "password",
    label: "Password reset",
    subject: "Can't log in",
    body: "Hi, I forgot my password and can't sign in to my account. How do I reset it?",
    tier: "pro",
  },
  {
    id: "invoice",
    label: "Invoice download",
    subject: "Need last month's invoice",
    body: "Where do I download my invoice? My finance team needs the PDF receipt for our records.",
    tier: "enterprise",
  },
  {
    id: "refund",
    label: "Refund request",
    subject: "Want a refund",
    body: "I was charged for the annual plan but changed my mind. I'd like a refund of last month's payment please.",
    tier: "pro",
  },
  {
    id: "hacked",
    label: "Hacked account",
    subject: "I think I've been hacked",
    body: "Someone changed the email on my account and I can't get in. I didn't recognize the last login — I think my account was hacked. Help!",
    tier: "pro",
  },
  {
    id: "legal",
    label: "Legal threat",
    subject: "This is unacceptable",
    body: "Your product lost my data and I've had enough. I'll see you in court — my lawyer will be in touch.",
    tier: "enterprise",
  },
];

const TIERS: CustomerTier[] = ["free", "pro", "enterprise"];

export default function NewTicket({ onResolved }: { onResolved: (r: Resolution) => void }) {
  const [subject, setSubject] = useState(PRESETS[0].subject);
  const [body, setBody] = useState(PRESETS[0].body);
  const [tier, setTier] = useState<CustomerTier>(PRESETS[0].tier);
  const [activePreset, setActivePreset] = useState(PRESETS[0].id);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function loadPreset(p: Preset) {
    setActivePreset(p.id);
    setSubject(p.subject);
    setBody(p.body);
    setTier(p.tier);
    setError(null);
  }

  async function submit() {
    if (loading || !body.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const input: TicketInput = { subject, body, customer_tier: tier };
      onResolved(await api.createTicket(input));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong");
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5 shadow-xl">
      <div className="mb-4 flex items-center justify-between">
        <h2 className="text-sm font-semibold tracking-wide text-slate-200">New ticket</h2>
        <span className="text-[11px] uppercase tracking-widest text-slate-500">classify → retrieve → decide → draft</span>
      </div>

      <div className="mb-4 flex flex-wrap gap-2">
        {PRESETS.map((p) => (
          <button
            key={p.id}
            onClick={() => loadPreset(p)}
            disabled={loading}
            className={`rounded-full border px-3 py-1 text-xs transition ${
              p.id === activePreset
                ? "border-indigo-400/50 bg-indigo-500/20 text-indigo-200"
                : "border-slate-700 bg-slate-800/50 text-slate-400 hover:border-slate-600"
            }`}
          >
            {p.label}
          </button>
        ))}
      </div>

      <label className="mb-1 block text-xs text-slate-400">Subject</label>
      <input
        value={subject}
        onChange={(e) => setSubject(e.target.value)}
        disabled={loading}
        maxLength={200}
        className="mb-3 w-full rounded-lg border border-slate-700 bg-slate-950/60 px-3 py-2 text-sm text-slate-100 outline-none focus:border-indigo-500"
      />

      <label className="mb-1 block text-xs text-slate-400">Customer message</label>
      <textarea
        value={body}
        onChange={(e) => setBody(e.target.value)}
        disabled={loading}
        rows={4}
        maxLength={4000}
        className="mb-3 w-full resize-y rounded-lg border border-slate-700 bg-slate-950/60 px-3 py-2 text-sm leading-relaxed text-slate-100 outline-none focus:border-indigo-500"
      />

      <div className="flex items-center justify-between gap-3">
        <label className="flex items-center gap-2 text-xs text-slate-400">
          Tier
          <select
            value={tier}
            onChange={(e) => setTier(e.target.value as CustomerTier)}
            disabled={loading}
            className="rounded-lg border border-slate-700 bg-slate-950/60 px-2 py-1.5 text-sm text-slate-100 outline-none focus:border-indigo-500"
          >
            {TIERS.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
        </label>

        <button
          onClick={submit}
          disabled={loading}
          className="rounded-lg bg-indigo-500 px-5 py-2 text-sm font-medium text-white transition hover:bg-indigo-400 disabled:opacity-50"
        >
          {loading ? "Resolving…" : "Resolve ticket"}
        </button>
      </div>

      {error && <p className="mt-3 rounded-lg bg-rose-500/10 px-3 py-2 text-xs text-rose-300">{error}</p>}
    </section>
  );
}
