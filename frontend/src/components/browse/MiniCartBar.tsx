import { Link } from "react-router-dom";
import { ChevronRight, ShoppingBag } from "lucide-react";
import { useCart } from "../../cart/CartContext";

/** Floating summary shown on browse pages while the cart has items. Sits above the mobile tab bar. */
export default function MiniCartBar() {
  const { cart, count } = useCart();
  if (count === 0) return null;
  return (
    <div className="pointer-events-none fixed inset-x-0 bottom-20 z-30 px-4 lg:bottom-6 lg:left-64">
      <Link
        to="/cart"
        className="pointer-events-auto mx-auto flex max-w-xl animate-rise items-center justify-between gap-3 rounded-card bg-gradient-to-r from-brand-600 to-accent-500 px-5 py-3.5 text-white shadow-soft"
      >
        <span className="flex items-center gap-3 text-sm font-semibold">
          <ShoppingBag className="size-5" aria-hidden />
          {count} {count === 1 ? "item" : "items"} · ₹{cart?.total ?? 0}
        </span>
        <span className="flex items-center gap-1 text-sm font-semibold">View cart<ChevronRight className="size-4" aria-hidden /></span>
      </Link>
    </div>
  );
}
