import type { Cart, Preview } from "./client";

export type ChatState = "BROWSING" | "CART_BUILDING" | "PREVIEW_SHOWN" | "WARNINGS_PENDING" | "PLACED";

export interface TraceInfo {
  tool: string;
  args_summary: string;
  result_summary: string;
  duration_ms: number;
  ok: boolean;
}

/** Time- and season-aware ideas for the chat empty state (GET /api/suggestions). */
export interface DaySuggestions {
  headline: string;
  prompts: string[];
}

/** Invite link of a group order started from the chat (the `group` event). */
export interface GroupInvite {
  group_id: string;
  share_url: string;
  share_path: string;
  restaurant: string;
  expires_at: string;
}
export interface PlacedOrder {
  order_id: string;
  status: string;
  eta_minutes: number;
  total: number;
  restaurant: { id: string; name: string };
  address: string;
  placed_at: string;
}

export interface ChatMessage {
  id: number;
  serverId?: string; // id of the stored message when it came from the history
  role: "user" | "assistant" | "status";
  text: string;
  traces: TraceInfo[];
  at: number;
  cart?: Cart;
  preview?: Preview;
  order?: PlacedOrder;
  group?: GroupInvite;
  suggestions?: string[];
}

export interface ChatHistory {
  conversation_id: string;
  state: ChatState;
  last_preview: unknown;
  messages: { id: string; role: "user" | "assistant"; content: string }[];
}
export interface ConversationSummary {
  id: string;
  title: string;
  updated_at: string | null;
  preview: string;
  message_count: number;
}

export type ChatPayload =
  | { message: string }
  | { action: { type: "confirm" | "decline"; confirmation_id: string } };
