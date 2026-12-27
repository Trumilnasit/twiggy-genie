import { VegMark } from "../../ui";
import { useCart } from "../../cart/CartContext";
import type { Cart } from "../../api/client";
import { QuantityStepper } from "./QuantityStepper";


export function CartLines({ cart }: { cart: Cart }) {
  const { setQuantity } = useCart();
  return (
    <ul className="divide-y divide-stone-100">
      {cart.lines.map((l) => (
        <li key={l.dish_id} className="flex items-center gap-3 py-3">
          {l.veg_type && <VegMark type={l.veg_type} />}
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-medium text-stone-900">{l.name}</p>
            <p className="text-xs text-stone-500">₹{l.price} each</p>
          </div>
          <QuantityStepper name={l.name} quantity={l.quantity} onChange={(q) => setQuantity(l.dish_id, q)} />
          <p className="w-16 text-right text-sm font-semibold tabular-nums">₹{l.line_total}</p>
        </li>
      ))}
    </ul>
  );
}
