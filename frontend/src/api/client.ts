const TOKEN_KEY = "twiggy_token";

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (token: string) => localStorage.setItem(TOKEN_KEY, token),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};

export class ApiError extends Error {
  constructor(
    public code: string,
    message: string,
    public details: Record<string, unknown> = {},
    public hint = "",
    public status = 0,
  ) {
    super(message);
  }
}

export type Diet = "veg" | "eggetarian" | "nonveg" | "jain";

export interface Profile {
  name: string;
  city: string;
  neighbourhood: string;
  address_line: string;
  address: string;
  lat: number;
  lng: number;
  diet: Diet;
  allergens: string[];
  default_budget: number | null;
}

export interface User extends Profile {
  id: string;
  email: string;
  onboarded: boolean;
  is_eval?: boolean;
}
export interface SignupInput {
  name: string;
  email: string;
  password: string;
  confirm_password: string;
}

export interface AuthResponse {
  token: string;
  user: User;
}

export interface Dish {
  id: string;
  name: string;
  price: number;
  veg_type: "veg" | "egg" | "nonveg";
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[];
  eta_minutes: number;
  rating: number;
}

export interface Restaurant {
  id: string;
  name: string;
  cuisine: string;
  rating: number;
  is_open: boolean;
  distance_km: number;
  description: string;
  dishes: Dish[];
}

export interface SearchResult {
  restaurants: Restaurant[];
  hidden_unsafe_count: number;
  [key: string]: unknown;
}

export interface CartLine {
  dish_id: string;
  name: string;
  price: number;
  quantity: number;
  line_total: number;
  veg_type?: "veg" | "egg" | "nonveg";
}

export interface Cart {
  restaurant: { id: string; name: string; cuisine?: string | null } | null;
  lines: CartLine[];
  total: number;
  budget: number | null;
  warnings_preview: string[];
  eta_minutes: number | null;
  version: number;
  item_count: number;
}

export interface Preview {
  confirmation_id: string;
  expires_at: string;
  restaurant: { id: string; name: string };
  lines: CartLine[];
  total: number;
  eta_minutes: number;
  address: string;
  warnings: string[];
  over_budget_by: number | null;
  payment_note: string;
  summary: string;
  profile_applied: { diet: Diet; allergens: string[]; budget: number | null; address: string };
}

export interface OrderStatus {
  order_id: string;
  status: string;
  history: { status: string; at: string }[];
  remaining_eta_minutes: number | null;
  total: number;
  restaurant: { id: string; name: string };
  address: string;
  placed_at: string;
  items: { dish_id: string; name: string; price: number; quantity: number; veg_type?: "veg" | "egg" | "nonveg" | null }[];
}

export interface OrderSummary {
  order_id: string;
  status: string;
  total: number;
  restaurant_name: string;
  restaurant: { id: string; name: string };
  items: OrderStatus["items"];
  placed_at: string;
  eta_remaining: number | null;
}

export interface HealthInfo {
  status: string;
  database: string;
  simulator_mode: "demo" | "realistic";
  models: unknown;
}

let onUnauthorized: (() => void) | null = null;
/** AuthContext registers this so any expired-session response logs the user out in one place. */
export const setUnauthorizedHandler = (handler: (() => void) | null) => {
  onUnauthorized = handler;
};

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = {};
  const token = tokenStore.get();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  let response: Response;
  try {
    response = await fetch(path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
  } catch {
    throw new ApiError("NETWORK_ERROR", "Cannot reach the server.", {}, "Check your connection and retry.");
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    if (response.status === 401 && token && !path.startsWith("/api/auth/")) onUnauthorized?.();
    const e = data?.error;
    throw new ApiError(
      e?.code ?? "HTTP_ERROR",
      e?.message ?? `Request failed (${response.status}).`,
      e?.details ?? {},
      e?.hint ?? "",
      response.status,
    );
  }
  return data as T;
}

export const api = {
  get: <T>(path: string) => request<T>("GET", path),
  post: <T>(path: string, body?: unknown) => request<T>("POST", path, body ?? {}),
  put: <T>(path: string, body: unknown) => request<T>("PUT", path, body),
  patch: <T>(path: string, body: unknown) => request<T>("PATCH", path, body),
  delete: <T>(path: string) => request<T>("DELETE", path),
};

export interface UsualSuggestion {
  restaurant: { id: string; name: string };
  dish: { id: string; name: string };
  message: string;
}

export const chatApi = {
  preferences: () => api.get<{ suggestion: UsualSuggestion | null }>("/api/preferences"),
  cart: () => api.get<Cart>("/api/cart"),
  suggestions: () => api.get<import("./chatTypes").DaySuggestions>("/api/suggestions"),
  history: (conversationId: string) =>
    api.get<import("./chatTypes").ChatHistory>(`/api/chat/history?conversation_id=${encodeURIComponent(conversationId)}`),
  conversations: () => api.get<import("./chatTypes").ConversationSummary[]>("/api/chat/conversations"),
  createConversation: () => api.post<import("./chatTypes").ConversationSummary>("/api/chat/conversations"),
  renameConversation: (id: string, title: string) =>
    api.patch<import("./chatTypes").ConversationSummary>(`/api/chat/conversations/${encodeURIComponent(id)}`, { title }),
  deleteConversation: (id: string) => api.delete<null>(`/api/chat/conversations/${encodeURIComponent(id)}`),
};
