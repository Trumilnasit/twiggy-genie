import { useEffect, useRef } from "react";
import { Link, useLocation } from "react-router-dom";
import { X } from "lucide-react";
import { Button, Skeleton } from "../../ui";
import { useCart } from "../../cart/CartContext";
import { CartLines } from "./CartLines";
import { CartSummary } from "./CartSummary";
import { EmptyCart } from "./EmptyCart";
import StartGroupButton from "../group/StartGroupButton";

/** Slide-over cart opened from the top bar. ESC and the dark overlay close it. */
export function CartDrawer() {
  const { cart, loading, drawerOpen, closeDrawer } = useCart();
  const { pathname } = useLocation();
  const panel = useRef<HTMLDivElement>(null);

  useEffect(() => { closeDrawer(); }, [pathname, closeDrawer]);
  useEffect(() => {
    if (!drawerOpen) return;
    panel.current?.focus();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && closeDrawer();
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [drawerOpen, closeDrawer]);

  if (!drawerOpen) return null;
  const empty = !cart || cart.lines.length === 0;
  return (
    <div className="fixed inset-0 z-50">
      <div className="absolute inset-0 bg-stone-900/50" onClick={closeDrawer} aria-hidden data-testid="drawer-overlay" />
      <div ref={panel} role="dialog" aria-modal="true" aria-label="Your cart" tabIndex={-1} className="absolute inset-y-0 right-0 flex w-full animate-rise flex-col bg-white shadow-soft sm:max-w-md">
        <header className="flex items-center justify-between border-b border-stone-200 px-5 py-4">
          <div>
            <h2 className="text-lg font-semibold">Your cart</h2>
            {cart?.restaurant && !empty && <p className="text-sm text-stone-500">{cart.restaurant.name}{cart.restaurant.cuisine ? ` · ${cart.restaurant.cuisine}` : ""}</p>}
          </div>
          <button onClick={closeDrawer} aria-label="Close cart" className="grid size-9 place-items-center rounded-lg text-stone-500 hover:bg-stone-100"><X className="size-5" /></button>
        </header>
        <div className="flex-1 overflow-y-auto px-5 py-3">
          {loading && !cart ? <Skeleton className="h-40" /> : empty ? <EmptyCart onNavigate={closeDrawer} /> : (
            <>
              <CartLines cart={cart} />
              <div className="mt-4 border-t border-stone-200 pt-4"><CartSummary cart={cart} onNavigate={closeDrawer} /></div>
            </>
          )}
        </div>
        {!empty && (
          <footer className="space-y-2 border-t border-stone-200 p-5">
            <Link to="/checkout" className="block"><Button className="w-full" size="lg">Checkout</Button></Link>
            <Link to="/cart" className="block"><Button className="w-full" variant="secondary">View full cart</Button></Link>
            <StartGroupButton className="w-full" onStarted={closeDrawer} />
          </footer>
        )}
      </div>
    </div>
  );
}
