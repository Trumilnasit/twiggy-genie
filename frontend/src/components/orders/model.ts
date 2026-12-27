import type { OrderStatus } from "../../api/client";
export const STEPS = [
  { status: "PLACED", label: "Placed" },
  { status: "ACCEPTED", label: "Accepted" },
  { status: "PREPARING", label: "Preparing" },
  { status: "OUT_FOR_DELIVERY", label: "Out for delivery" },
  { status: "DELIVERED", label: "Delivered" },
];
export const CANCELLABLE = ["PLACED", "ACCEPTED", "PREPARING"];
export const TERMINAL = ["DELIVERED", "CANCELLED"];
export const HEADLINES: Record<string, string> = {
  PLACED: "Order placed",
  ACCEPTED: "Restaurant accepted your order",
  PREPARING: "Preparing your food",
  OUT_FOR_DELIVERY: "On the way to you",
  DELIVERED: "Delivered",
  CANCELLED: "Order cancelled",
};
/** Order line as returned by GET /api/orders and GET /api/orders/{id}; `veg_type` is null for orders placed before it was stored. */
export interface OrderItem {
  dish_id: string;
  name: string;
  price: number;
  quantity: number;
  veg_type?: "veg" | "egg" | "nonveg" | null;
}
export type ActiveOrder = Omit<OrderStatus, "items"> & { items: OrderItem[] };
/** Row of GET /api/orders. */
export interface HistoryOrder {
  order_id: string;
  status: string;
  total: number;
  restaurant_name?: string;
  restaurant?: { id: string; name: string };
  placed_at: string;
  items?: OrderItem[];
}
export const restaurantName = (o: HistoryOrder) => o.restaurant?.name ?? o.restaurant_name ?? "Restaurant";
export const rupees = (n: number) => `₹${n.toLocaleString("en-IN")}`;
export const shortId = (id: string) => (id.length > 8 ? `#${id.slice(-6).toUpperCase()}` : `#${id}`);
export const formatDate = (iso: string) =>
  new Date(iso).toLocaleString("en-IN", { day: "numeric", month: "short", year: "numeric", hour: "numeric", minute: "2-digit" });
export function itemsSummary(items: OrderItem[] | undefined): string {
  if (!items) return "";
  return items.map((i) => `${i.quantity} × ${i.name}`).join(", ");
}
