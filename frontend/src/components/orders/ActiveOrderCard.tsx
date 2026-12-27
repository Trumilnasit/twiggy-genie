import { Clock, MapPin, XCircle } from "lucide-react";
import { Badge, Button, Card } from "../../ui";
import { ItemList } from "./ItemList";
import { OrderStepper } from "./OrderStepper";
import { CANCELLABLE, HEADLINES, formatDate, rupees, shortId, type ActiveOrder } from "./model";
export function ActiveOrderCard({ order, onCancel }: { order: ActiveOrder; onCancel: () => void }) {
  const minutes = order.remaining_eta_minutes;
  return (
    <Card role="region" className="overflow-hidden" aria-label={`Order from ${order.restaurant.name}`}>
      <div className="bg-gradient-to-r from-brand-600 to-accent-500 p-5 text-white">
        <div className="flex flex-wrap items-center justify-between gap-2 text-sm text-white/90">
          <span>{shortId(order.order_id)} · {formatDate(order.placed_at)}</span>
          {minutes !== null && order.status !== "DELIVERED" && (
            <span className="inline-flex items-center gap-1 rounded-full bg-white/20 px-3 py-1 font-medium text-white">
              <Clock className="size-4" aria-hidden />About {minutes} min left
            </span>
          )}
        </div>
        <h2 className="mt-3 text-2xl font-bold">{HEADLINES[order.status] ?? order.status}</h2>
        <p className="text-white/90">{order.restaurant.name}</p>
      </div>
      <div className="space-y-5 p-5">
        <OrderStepper status={order.status} />
        <ItemList items={order.items} />
        <div className="flex items-center justify-between border-t border-stone-100 pt-3 font-semibold">
          <span>Total <Badge className="ml-1 align-middle">Pay on delivery</Badge></span>
          <span>{rupees(order.total)}</span>
        </div>
        <p className="flex items-start gap-2 text-sm text-stone-600"><MapPin className="mt-0.5 size-4 shrink-0 text-stone-400" aria-hidden /><span className="break-words">{order.address}</span></p>
        {CANCELLABLE.includes(order.status) && (
          <Button variant="secondary" onClick={onCancel} className="border-red-200 text-red-700 hover:bg-red-50">
            <XCircle className="size-4" aria-hidden />Cancel order
          </Button>
        )}
      </div>
    </Card>
  );
}
