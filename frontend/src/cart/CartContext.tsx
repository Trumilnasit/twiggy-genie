import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { api, chatApi } from "../api/client";
import type { Cart } from "../api/client";
import { useToast } from "../ui";

const CART_CHANGED = "twiggy:cart-changed";
/** Call after any cart mutation so the shell badge (and any `useCart` consumer) refreshes. */
export const notifyCartChanged = () => window.dispatchEvent(new Event(CART_CHANGED));

export const MAX_LINE_QUANTITY = 20;

interface CartState {
  cart: Cart | null;
  count: number;
  loading: boolean;
  drawerOpen: boolean;
  openDrawer: () => void;
  closeDrawer: () => void;
  refresh: () => Promise<void>;
  setQuantity: (dishId: string, quantity: number) => Promise<void>;
  clear: () => Promise<void>;
}

const CartContext = createContext<CartState | null>(null);

/** Local guess of the cart after a quantity change, shown instantly while the server confirms. */
function withQuantity(cart: Cart, dishId: string, quantity: number): Cart {
  const lines = cart.lines
    .map((l) => (l.dish_id === dishId ? { ...l, quantity, line_total: l.price * quantity } : l))
    .filter((l) => l.quantity > 0);
  return {
    ...cart,
    lines,
    total: lines.reduce((sum, l) => sum + l.line_total, 0),
    item_count: lines.reduce((sum, l) => sum + l.quantity, 0),
    restaurant: lines.length ? cart.restaurant : null,
  };
}

export function CartProvider({ children }: { children: ReactNode }) {
  const toast = useToast();
  const [cart, setCart] = useState<Cart | null>(null);
  const [loading, setLoading] = useState(true);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const latest = useRef(0); // only the newest request may write state, so fast clicks cannot show stale data
  const current = useRef<Cart | null>(null);
  current.current = cart;

  const refresh = useCallback(async () => {
    const ticket = ++latest.current;
    try {
      const fresh = await chatApi.cart();
      if (ticket === latest.current) setCart(fresh);
    } catch {
      if (ticket === latest.current) setCart(null);
    } finally {
      if (ticket === latest.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
    window.addEventListener(CART_CHANGED, refresh);
    return () => window.removeEventListener(CART_CHANGED, refresh);
  }, [refresh]);

  const mutate = useCallback(async (optimistic: Cart | null, body: unknown, failure: string) => {
    const before = current.current;
    const ticket = ++latest.current;
    if (optimistic) setCart(optimistic);
    try {
      const saved = await api.post<Cart>("/api/cart/items", body);
      if (ticket === latest.current) setCart(saved);
    } catch (e) {
      if (ticket === latest.current) setCart(before);
      toast(e instanceof Error && e.message ? e.message : failure, "error");
    }
  }, [toast]);

  const setQuantity = useCallback((dishId: string, quantity: number) => {
    const q = Math.max(0, Math.min(MAX_LINE_QUANTITY, quantity));
    const optimistic = current.current ? withQuantity(current.current, dishId, q) : null;
    return mutate(optimistic, { dish_id: dishId, quantity: q, mode: "set_quantity" }, "Could not update your cart.");
  }, [mutate]);

  const clear = useCallback(async () => {
    const lines = current.current?.lines ?? [];
    if (!lines.length) return;
    const items = lines.map((l) => ({ dish_id: l.dish_id, quantity: 0 }));
    const empty = { ...current.current!, lines: [], total: 0, item_count: 0, restaurant: null, warnings_preview: [] };
    await mutate(empty, { items, mode: "set_quantity" }, "Could not clear your cart.");
  }, [mutate]);

  const openDrawer = useCallback(() => setDrawerOpen(true), []);
  const closeDrawer = useCallback(() => setDrawerOpen(false), []);
  const value = useMemo(() => ({
    cart, count: cart?.item_count ?? 0, loading, drawerOpen, openDrawer, closeDrawer, refresh, setQuantity, clear,
  }), [cart, loading, drawerOpen, openDrawer, closeDrawer, refresh, setQuantity, clear]);
  return <CartContext.Provider value={value}>{children}</CartContext.Provider>;
}

export function useCart(): CartState {
  const ctx = useContext(CartContext);
  if (!ctx) throw new Error("useCart must be used inside CartProvider");
  return ctx;
}
