import { Link } from "react-router-dom";
import { Bike } from "lucide-react";
import type { PlacedOrder } from "../../api/chatTypes";
import type { OrderStatus } from "../../api/client";
import { Card, cn } from "../../ui";
import { money } from "./format";
export const STEPS = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"];
const pretty = (s: string) => s.replaceAll("_", " ").toLowerCase().replace(/^\w/, (c) => c.toUpperCase());
const shortId = (id: string) => `#${id.slice(-6).toUpperCase()}`;
export function OrderPlacedCard({ order }: { order: PlacedOrder }) {
  return (
    <Card role="region" aria-label="Order placed" className="animate-rise border-green-300 bg-green-50 p-4 text-sm">
      <div className="flex items-center gap-3">
        <svg viewBox="0 0 24 24" className="size-10 shrink-0 rounded-full bg-green-600 p-2 text-white" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
          <path d="M5 12.5l4.5 4.5L19 7.5" strokeDasharray="24" strokeDashoffset="0">
            <animate attributeName="stroke-dashoffset" from="24" to="0" dur="0.5s" fill="freeze" />
          </path>
        </svg>
        <div>
          <h3 className="text-base font-semibold text-green-900">Order placed</h3>
          <p className="text-green-800">Order {shortId(order.order_id)} from {order.restaurant.name}</p>
        </div>
      </div>
      <p className="mt-3 text-green-900">Arriving in about {order.eta_minutes} min · {money(order.total)} · pay on delivery</p>
      <Link to="/orders" className="mt-3 inline-flex h-9 items-center rounded-control bg-green-700 px-4 text-sm font-medium text-white hover:bg-green-800">Track order</Link>
    </Card>
  );
}
/** Step pills used by the Orders page and the chat tracker. */
export function Timeline({ status }: { status: string }) {
  if (status === "CANCELLED") return <p className="font-medium text-red-700">CANCELLED</p>;
  const reached = STEPS.indexOf(status);
  return (
    <ol className="flex flex-wrap gap-1 text-xs">
      {STEPS.map((s, i) => (
        <li key={s} aria-current={i === reached ? "step" : undefined}
          className={cn("rounded-full px-2 py-0.5", i <= reached ? "bg-green-600 text-white" : "bg-stone-100 text-stone-500")}>
          {s}
        </li>
      ))}
    </ol>
  );
}
export default function OrderTracker({ orders }: { orders: OrderStatus[] }) {
  if (orders.length === 0) return null;
  return (
    <Card role="region" aria-label="Order tracker" className="p-4 text-sm">
      <h2 className="mb-3 flex items-center gap-2 font-semibold"><Bike className="size-4 text-brand-600" aria-hidden />Order tracking</h2>
      <ul className="space-y-4">
        {orders.map((o) => (
          <li key={o.order_id} className="space-y-1.5">
            <p className="font-medium">{o.restaurant.name} <span className="font-normal text-stone-500">{shortId(o.order_id)}</span></p>
            <p className="text-stone-600">{pretty(o.status)}{o.remaining_eta_minutes !== null && ` · about ${o.remaining_eta_minutes} min left`}</p>
            <Timeline status={o.status} />
          </li>
        ))}
      </ul>
    </Card>
  );
}
