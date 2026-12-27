import { useState } from "react";
import { api, ApiError } from "../../api/client";
import { friendlyError } from "../../api/errors";
import { notifyCartChanged } from "../../cart/CartContext";
import { restaurantName, type HistoryOrder, type OrderItem } from "./model";
export interface Failure {
  name: string;
  reason: string;
}
export type ReorderDialog =
  | { kind: "conflict"; order: HistoryOrder; current: string; itemCount: number }
  | { kind: "done"; restaurant: string; added: number; failed: Failure[] };
function reasonFor(e: unknown): string {
  if (e instanceof ApiError) {
    const violation = String(e.details.violation ?? "");
    if (e.code === "ALLERGEN_CONFLICT") return `contains ${violation.replace("_", " ")}, which you avoid`;
    if (e.code === "DIET_CONFLICT") return `doesn't fit your ${violation} diet`;
    if (e.code === "RESTAURANT_CLOSED") return "the restaurant is closed";
    if (e.code === "NOT_DELIVERABLE") return "the restaurant is too far to deliver";
  }
  return friendlyError(e, "unavailable right now");
}
/** Adds an old order's dishes one by one so one blocked dish does not stop the others. */
export function useReorder() {
  const [busyId, setBusyId] = useState<string | null>(null);
  const [dialog, setDialog] = useState<ReorderDialog | null>(null);
  async function reorder(order: HistoryOrder, replaceCart = false) {
    setBusyId(order.order_id);
    let replace = replaceCart;
    let added = 0;
    const failed: Failure[] = [];
    try {
      for (const item of order.items as OrderItem[]) {
        try {
          await api.post("/api/cart/items", { items: [{ dish_id: item.dish_id, quantity: item.quantity }], mode: "add", replace_cart: replace });
          added += 1;
          replace = false;
        } catch (e) {
          if (e instanceof ApiError && e.code === "CART_RESTAURANT_CONFLICT") {
            const current = e.details.current_restaurant as { name: string } | undefined;
            return setDialog({ kind: "conflict", order, current: current?.name ?? "another restaurant", itemCount: Number(e.details.item_count ?? 0) });
          }
          failed.push({ name: item.name, reason: reasonFor(e) });
        }
      }
      if (added > 0) notifyCartChanged();
      setDialog({ kind: "done", restaurant: restaurantName(order), added, failed });
    } finally {
      setBusyId(null);
    }
  }
  return { busyId, dialog, reorder, close: () => setDialog(null) };
}
