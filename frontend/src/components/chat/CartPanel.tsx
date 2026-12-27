import { Link } from "react-router-dom";
import { ShoppingBag } from "lucide-react";
import type { Cart } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";
import { Card } from "../../ui";
import StartGroupButton from "../group/StartGroupButton";
import { money } from "./format";
/** Compact live cart summary for the side column. */
export default function CartPanel({ cart }: { cart: Cart | null }) {
  const { user } = useAuth();
  const empty = !cart || cart.lines.length === 0;
  return (
    <Card role="region" aria-label="Cart" className="p-4 text-sm">
      <h2 className="mb-3 flex items-center gap-2 font-semibold"><ShoppingBag className="size-4 text-brand-600" aria-hidden />Your cart</h2>
      {user && <p className="-mt-2 mb-3 text-xs text-stone-500">Delivering in {user.city}</p>}
      {empty ? (
        <p className="text-stone-500">Your cart is empty. Ask Genie for something to eat.</p>
      ) : (
        <>
          <p className="mb-2 font-medium">{cart.restaurant?.name}{cart.restaurant?.cuisine && <span className="font-normal text-stone-500"> · {cart.restaurant.cuisine}</span>}</p>
          <ul className="space-y-1">
            {cart.lines.map((l) => (
              <li key={l.dish_id} className="flex justify-between gap-2"><span className="min-w-0 break-words">{l.quantity} × {l.name}</span><span>{money(l.line_total)}</span></li>
            ))}
          </ul>
          <p className="mt-3 flex justify-between border-t border-stone-100 pt-2 font-semibold"><span>Total</span><span>{money(cart.total)}</span></p>
          {cart.budget !== null && (
            <p className={cart.total > cart.budget ? "mt-1 text-amber-700" : "mt-1 text-stone-500"}>
              {cart.total > cart.budget ? `${money(cart.total - cart.budget)} over your budget` : `${money(cart.budget - cart.total)} left in your budget`}
            </p>
          )}
          {cart.eta_minutes !== null && <p className="text-stone-500">Ready in about {cart.eta_minutes} min</p>}
          <Link to="/cart" className="mt-3 inline-flex h-10 w-full items-center justify-center rounded-control bg-gradient-to-r from-brand-600 to-accent-500 font-medium text-white hover:brightness-110">Review &amp; checkout</Link>
          <StartGroupButton label="Share with friends" variant="ghost" className="mt-1 w-full" />
        </>
      )}
    </Card>
  );
}
