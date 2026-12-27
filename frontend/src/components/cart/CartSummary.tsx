import { Clock } from "lucide-react";
import { Badge } from "../../ui";
import type { Cart } from "../../api/client";
import { BudgetMeter } from "./BudgetMeter";
import { DeliveryAddress } from "./DeliveryAddress";

export function CartSummary({ cart, onNavigate }: { cart: Cart; onNavigate?: () => void }) {
  return (
    <div className="space-y-4">
      <div className="space-y-1 text-sm">
        <div className="flex justify-between text-stone-600"><span>Subtotal</span><span>₹{cart.total}</span></div>
        <div className="flex justify-between text-base font-semibold"><span>Total</span><span>₹{cart.total}</span></div>
      </div>
      <BudgetMeter total={cart.total} budget={cart.budget} />
      {cart.eta_minutes != null && <Badge tone="brand"><Clock className="size-3.5" aria-hidden />Arrives in about {cart.eta_minutes} min</Badge>}
      <DeliveryAddress onNavigate={onNavigate} />
    </div>
  );
}
