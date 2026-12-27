import { ShoppingBag } from "lucide-react";
import type { Cart } from "../../api/client";
import { Card } from "../../ui";
import { money } from "./format";
/** Compact "Added to your cart" card shown in the thread after the cart changes. */
export default function CartAddedCard({ cart }: { cart: Cart }) {
  return (
    <Card role="region" aria-label="Added to your cart" className="animate-rise p-3 text-sm">
      <p className="mb-2 flex items-center gap-2 font-semibold"><ShoppingBag className="size-4 text-brand-600" aria-hidden />Added to your cart{cart.restaurant && <span className="font-normal text-stone-500"> · {cart.restaurant.name}{cart.restaurant.cuisine ? ` (${cart.restaurant.cuisine})` : ""}</span>}</p>
      <ul className="space-y-1">
        {cart.lines.map((l) => (
          <li key={l.dish_id} className="flex justify-between gap-2"><span className="min-w-0 break-words">{l.quantity} × {l.name}</span><span>{money(l.line_total)}</span></li>
        ))}
      </ul>
      <p className="mt-2 flex justify-between border-t border-stone-100 pt-2 font-semibold"><span>Total</span><span>{money(cart.total)}</span></p>
    </Card>
  );
}
