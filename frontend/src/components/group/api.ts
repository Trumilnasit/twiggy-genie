import { api, type CartLine } from "../../api/client";
import type { Menu } from "../../api/extra";

export type GroupStatus = "OPEN" | "LOCKED" | "ORDERED" | "CANCELLED" | "EXPIRED";

export interface GroupMember {
  member_id: string;
  name: string;
  is_host: boolean;
  is_you: boolean;
  items: CartLine[];
  subtotal: number;
}

export interface GroupReview {
  confirmation_id: string;
  expires_at: string;
  restaurant: { id: string; name: string };
  lines: CartLine[];
  total: number;
  eta_minutes: number | null;
  address: string;
  warnings: string[];
}

export interface Group {
  id: string;
  status: GroupStatus;
  restaurant: { id: string; name: string };
  host: { name: string };
  invite_code: string;
  share_url: string;
  expires_at: string;
  members: GroupMember[];
  total: number;
  your_member_id: string;
  is_host: boolean;
  order_id: string | null;
  review: GroupReview | null;
}

export interface InviteInfo {
  host_name: string;
  restaurant: { id: string; name: string };
  status: GroupStatus;
  expires_at: string;
}

export interface PlacedGroupOrder {
  order_id: string;
  eta_minutes: number;
  total: number;
  restaurant: { id: string; name: string };
}

const base = (id: string) => `/api/groups/${encodeURIComponent(id)}`;

export const groupApi = {
  start: (restaurantId?: string) => api.post<Group>("/api/groups", { restaurant_id: restaurantId ?? null }),
  invite: (code: string) => api.get<InviteInfo>(`/api/groups/invite/${encodeURIComponent(code)}`),
  join: (code: string) => api.post<Group>("/api/groups/join", { invite_code: code }),
  get: (id: string) => api.get<Group>(base(id)),
  menu: (id: string) => api.get<Menu>(`${base(id)}/menu`),
  setItem: (id: string, dishId: string, quantity: number, mode: "add" | "set_quantity") =>
    api.post<Group>(`${base(id)}/items`, { dish_id: dishId, quantity, mode }),
  removeItem: (id: string, memberId: string, dishId: string) =>
    api.delete<Group>(`${base(id)}/members/${memberId}/items/${dishId}`),
  removeMember: (id: string, memberId: string) => api.delete<Group>(`${base(id)}/members/${memberId}`),
  checkout: (id: string) => api.post<Group>(`${base(id)}/checkout`),
  reopen: (id: string) => api.post<Group>(`${base(id)}/reopen`),
  cancel: (id: string) => api.post<Group>(`${base(id)}/cancel`),
  place: (id: string, confirmationId: string, warnings: string[]) =>
    api.post<PlacedGroupOrder>(`${base(id)}/place`, { confirmation_id: confirmationId, acknowledge_warnings: warnings }),
};

/** Remembers an invite across sign-in and onboarding, so the friend lands back on the join page. */
const PENDING_KEY = "twiggy_pending_invite";
export const pendingInvite = {
  get: () => sessionStorage.getItem(PENDING_KEY),
  set: (code: string) => sessionStorage.setItem(PENDING_KEY, code),
  clear: () => sessionStorage.removeItem(PENDING_KEY),
};

export function timeLeft(expiresAt: string, now = Date.now()): string {
  const minutes = Math.max(0, Math.round((new Date(expiresAt).getTime() - now) / 60000));
  if (minutes >= 60) return `${Math.floor(minutes / 60)} h ${minutes % 60} min`;
  return `${minutes} min`;
}
