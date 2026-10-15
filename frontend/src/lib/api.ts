import type {
  Health,
  InboxItem,
  KBArticle,
  KBArticleInput,
  Resolution,
  TicketDetail,
  TicketInput,
} from "./types";

const BASE = "/api";

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(BASE + path, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      detail = body.detail || body.error || detail;
    } catch {
      /* ignore */
    }
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => req<Health>("/health"),
  createTicket: (input: TicketInput) =>
    req<Resolution>("/tickets", { method: "POST", body: JSON.stringify(input) }),
  inbox: () => req<{ tickets: InboxItem[] }>("/tickets").then((r) => r.tickets),
  ticket: (id: string) => req<TicketDetail>(`/tickets/${id}`),

  kbList: () => req<{ articles: KBArticle[] }>("/kb").then((r) => r.articles),
  kbCreate: (input: KBArticleInput) =>
    req<{ article: KBArticle; kb_indexed: number }>("/kb", {
      method: "POST",
      body: JSON.stringify(input),
    }),
  kbUpdate: (id: string, input: KBArticleInput) =>
    req<{ article: KBArticle; kb_indexed: number }>(`/kb/${id}`, {
      method: "PUT",
      body: JSON.stringify(input),
    }),
  kbDelete: (id: string) =>
    req<{ deleted: string; kb_indexed: number }>(`/kb/${id}`, { method: "DELETE" }),
};
