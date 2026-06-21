export type CustomerTier = "free" | "pro" | "enterprise";
export type Action = "resolve" | "escalate";

export interface Classification {
  category: string;
  intent: string;
  sentiment: string;
  priority: string;
}

export interface KBHit {
  id: string;
  title: string;
  score: number;
  snippet: string;
}

export interface Decision {
  action: Action;
  reason: string;
  confidence: number;
}

export interface Resolution {
  ticket_id: string;
  classification: Classification;
  sources: KBHit[];
  decision: Decision;
  reply: string;
  routing_note: string | null;
  backend: string;
  trace: string[];
  latency_ms: number;
  created_at: string;
}

export interface Health {
  status: string;
  ollama_reachable: boolean;
  generation_model: string;
  embed_model: string;
  cloud_api_enabled: boolean;
  available_models: string[];
  kb_indexed: number;
}

export interface InboxItem {
  id: string;
  subject: string;
  customer_tier: CustomerTier;
  created_at: string;
  category: string | null;
  action: Action | null;
  priority: string | null;
  confidence: number | null;
  backend: string | null;
}

// The detail endpoint returns the resolution as stored in SQLite — flat fields,
// not the nested {classification, decision} shape the live POST returns.
export interface StoredResolution {
  ticket_id: string;
  category: string;
  sentiment: string;
  priority: string;
  intent: string;
  action: Action;
  decision_reason: string;
  confidence: number;
  reply: string;
  routing_note: string | null;
  backend: string;
  sources: KBHit[];
  trace: string[];
  latency_ms: number;
  created_at: string;
}

export interface TicketDetail {
  ticket: {
    id: string;
    subject: string;
    body: string;
    customer_tier: CustomerTier;
    created_at: string;
  };
  resolution: StoredResolution | null;
}

export interface TicketInput {
  subject: string;
  body: string;
  customer_tier: CustomerTier;
}

export interface KBArticle {
  id: string;
  title: string;
  category: string;
  body: string;
}

// Create omits id (derived from title server-side); update sends the same shape.
export interface KBArticleInput {
  id?: string;
  title: string;
  category: string;
  body: string;
}
