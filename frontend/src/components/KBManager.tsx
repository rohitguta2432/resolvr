import { useCallback, useEffect, useState } from "react";
import { api } from "../lib/api";
import type { KBArticle, KBArticleInput } from "../lib/types";

type Draft = KBArticleInput & { editingId: string | null };

const EMPTY: Draft = { editingId: null, title: "", category: "", body: "" };

export default function KBManager({ onChanged }: { onChanged?: (count: number) => void }) {
  const [articles, setArticles] = useState<KBArticle[]>([]);
  const [draft, setDraft] = useState<Draft>(EMPTY);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const refresh = useCallback(() => {
    api.kbList().then(setArticles).catch(() => {});
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  function startNew() {
    setDraft(EMPTY);
    setError(null);
    setNotice(null);
  }

  function startEdit(a: KBArticle) {
    setDraft({ editingId: a.id, title: a.title, category: a.category, body: a.body });
    setError(null);
    setNotice(null);
  }

  async function save() {
    if (busy || !draft.title.trim() || !draft.category.trim() || !draft.body.trim()) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    const payload: KBArticleInput = {
      title: draft.title,
      category: draft.category,
      body: draft.body,
    };
    try {
      const res = draft.editingId
        ? await api.kbUpdate(draft.editingId, payload)
        : await api.kbCreate(payload);
      setNotice(`Saved “${res.article.title}” · re-embedded · ${res.kb_indexed} articles indexed`);
      onChanged?.(res.kb_indexed);
      setDraft(EMPTY);
      refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not save article");
    } finally {
      setBusy(false);
    }
  }

  async function remove(a: KBArticle) {
    if (busy || !window.confirm(`Delete “${a.title}”? This rebuilds the index.`)) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const res = await api.kbDelete(a.id);
      setNotice(`Deleted “${a.title}” · ${res.kb_indexed} articles indexed`);
      onChanged?.(res.kb_indexed);
      if (draft.editingId === a.id) setDraft(EMPTY);
      refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not delete article");
    } finally {
      setBusy(false);
    }
  }

  const editing = draft.editingId !== null;

  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5 shadow-xl">
      <div className="mb-4 flex items-center justify-between">
        <h2 className="text-sm font-semibold tracking-wide text-slate-200">Knowledge base</h2>
        <span className="text-[11px] uppercase tracking-widest text-slate-500">
          {articles.length} articles · edits re-embed
        </span>
      </div>

      {/* Editor */}
      <div className="mb-4 rounded-xl border border-slate-800 bg-slate-950/40 p-4">
        <div className="mb-3 flex items-center justify-between">
          <span className="text-xs font-medium text-slate-300">
            {editing ? `Editing ${draft.editingId}` : "New article"}
          </span>
          {editing && (
            <button onClick={startNew} disabled={busy} className="text-xs text-slate-400 hover:text-slate-200">
              + New instead
            </button>
          )}
        </div>

        <div className="mb-3 grid gap-3 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs text-slate-400">Title</label>
            <input
              value={draft.title}
              onChange={(e) => setDraft({ ...draft, title: e.target.value })}
              disabled={busy}
              maxLength={200}
              placeholder="Reset your password"
              className="w-full rounded-lg border border-slate-700 bg-slate-950/60 px-3 py-2 text-sm text-slate-100 outline-none focus:border-indigo-500"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-400">Category</label>
            <input
              value={draft.category}
              onChange={(e) => setDraft({ ...draft, category: e.target.value })}
              disabled={busy}
              maxLength={40}
              placeholder="account"
              className="w-full rounded-lg border border-slate-700 bg-slate-950/60 px-3 py-2 text-sm text-slate-100 outline-none focus:border-indigo-500"
            />
          </div>
        </div>

        <label className="mb-1 block text-xs text-slate-400">Body</label>
        <textarea
          value={draft.body}
          onChange={(e) => setDraft({ ...draft, body: e.target.value })}
          disabled={busy}
          rows={5}
          maxLength={8000}
          placeholder="Step-by-step answer the agent may ground its reply in…"
          className="mb-3 w-full resize-y rounded-lg border border-slate-700 bg-slate-950/60 px-3 py-2 text-sm leading-relaxed text-slate-100 outline-none focus:border-indigo-500"
        />

        <div className="flex justify-end gap-2">
          {editing && (
            <button
              onClick={startNew}
              disabled={busy}
              className="rounded-lg border border-slate-700 px-4 py-2 text-sm text-slate-300 transition hover:border-slate-600 disabled:opacity-50"
            >
              Cancel
            </button>
          )}
          <button
            onClick={save}
            disabled={busy || !draft.title.trim() || !draft.category.trim() || !draft.body.trim()}
            className="rounded-lg bg-indigo-500 px-5 py-2 text-sm font-medium text-white transition hover:bg-indigo-400 disabled:opacity-50"
          >
            {busy ? "Saving…" : editing ? "Save changes" : "Add article"}
          </button>
        </div>

        {error && <p className="mt-3 rounded-lg bg-rose-500/10 px-3 py-2 text-xs text-rose-300">{error}</p>}
        {notice && <p className="mt-3 rounded-lg bg-emerald-500/10 px-3 py-2 text-xs text-emerald-300">{notice}</p>}
      </div>

      {/* List */}
      <ul className="space-y-2">
        {articles.map((a) => (
          <li
            key={a.id}
            className={`rounded-xl border p-3 transition ${
              draft.editingId === a.id
                ? "border-indigo-400/50 bg-indigo-500/10"
                : "border-slate-800 bg-slate-950/30"
            }`}
          >
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <span className="truncate text-sm font-medium text-slate-200">{a.title}</span>
                  <span className="shrink-0 rounded-full bg-slate-800 px-2 py-0.5 text-[10px] uppercase tracking-wide text-slate-400">
                    {a.category}
                  </span>
                </div>
                <p className="mt-1 line-clamp-2 text-xs leading-relaxed text-slate-500">{a.body}</p>
              </div>
              <div className="flex shrink-0 gap-1">
                <button
                  onClick={() => startEdit(a)}
                  disabled={busy}
                  className="rounded-md border border-slate-700 px-2 py-1 text-xs text-slate-300 transition hover:border-slate-600 disabled:opacity-50"
                >
                  Edit
                </button>
                <button
                  onClick={() => remove(a)}
                  disabled={busy}
                  className="rounded-md border border-rose-500/30 px-2 py-1 text-xs text-rose-300 transition hover:border-rose-500/60 disabled:opacity-50"
                >
                  Delete
                </button>
              </div>
            </div>
          </li>
        ))}
        {articles.length === 0 && (
          <li className="rounded-xl border border-dashed border-slate-800 p-4 text-center text-xs text-slate-500">
            No KB articles yet — add one above so the agent has something to ground replies in.
          </li>
        )}
      </ul>
    </section>
  );
}
