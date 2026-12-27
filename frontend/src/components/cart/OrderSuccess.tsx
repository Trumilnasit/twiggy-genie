import { Link } from "react-router-dom";
import { Check, Clock } from "lucide-react";
import { Button, Card } from "../../ui";

export interface PlacedOrder {
  order_id: string;
  eta_minutes: number;
  total: number;
  restaurant: { id: string; name: string };
}

export function OrderSuccess({ order }: { order: PlacedOrder }) {
  return (
    <Card className="mx-auto max-w-md space-y-4 p-8 text-center">
      <span className="mx-auto grid size-16 animate-rise place-items-center rounded-full bg-green-100 text-green-600"><Check className="size-9" strokeWidth={3} aria-hidden /></span>
      <h2 className="text-xl font-bold">Order placed!</h2>
      <p className="text-sm text-stone-600">Order <span className="font-mono font-semibold">#{order.order_id.slice(-6).toUpperCase()}</span> from {order.restaurant.name}</p>
      <div className="flex justify-center gap-6 text-sm">
        <span className="flex items-center gap-1.5"><Clock className="size-4 text-brand-600" aria-hidden />About {order.eta_minutes} min</span>
        <span className="font-semibold">₹{order.total} · pay on delivery</span>
      </div>
      <div className="flex flex-wrap justify-center gap-2 pt-2">
        <Link to="/orders"><Button>Track order</Button></Link>
        <Link to="/browse"><Button variant="secondary">Keep browsing</Button></Link>
      </div>
    </Card>
  );
}
