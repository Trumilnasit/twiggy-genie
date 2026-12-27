import { useEffect, useMemo, useState } from "react";
import { useCart } from "../../cart/CartContext";
import { ApiError } from "../../api/client";
import { addDish, MAX_DISH_QUANTITY, setDishQuantity, type ConflictDetails } from "../../api/extra";
import { useToast } from "../../ui";
import ReplaceCartDialog from "../ReplaceCartDialog";

const messageOf = (e: unknown) => (e instanceof Error ? e.message : "Something went wrong. Please try again.");

/**
 * Cart actions for browse pages. `qtyOf` shows the quantity right away (optimistic) and falls back to the
 * server cart; a failed change is rolled back with an error toast. A restaurant conflict opens the replace dialog.
 */
export function useAddToCart() {
  const { cart } = useCart();
  const toast = useToast();
  const [pending, setPending] = useState<Record<string, number>>({});
  const [conflict, setConflict] = useState<{ dishId: string; name: string; details: ConflictDetails } | null>(null);
  const serverQty = useMemo(() => Object.fromEntries((cart?.lines ?? []).map((l) => [l.dish_id, l.quantity])), [cart]);
  useEffect(() => setPending({}), [cart]);

  const qtyOf = (dishId: string) => pending[dishId] ?? serverQty[dishId] ?? 0;
  const rollback = (dishId: string) => setPending((p) => { const { [dishId]: _, ...rest } = p; return rest; });

  async function setQty(dishId: string, quantity: number) {
    const next = Math.max(0, Math.min(MAX_DISH_QUANTITY, quantity));
    setPending((p) => ({ ...p, [dishId]: next }));
    try {
      await setDishQuantity(dishId, next);
    } catch (e) {
      rollback(dishId);
      toast(messageOf(e), "error");
    }
  }

  async function add(dishId: string, name: string, replace = false) {
    if (qtyOf(dishId) > 0) return setQty(dishId, qtyOf(dishId) + 1);
    setPending((p) => ({ ...p, [dishId]: 1 }));
    try {
      await addDish(dishId, replace);
      if (replace) toast(`Started a new cart with ${name}.`, "success");
    } catch (e) {
      rollback(dishId);
      if (e instanceof ApiError && e.code === "CART_RESTAURANT_CONFLICT") {
        setConflict({ dishId, name, details: e.details as unknown as ConflictDetails });
      } else {
        toast(messageOf(e), "error");
      }
    }
  }

  function replaceCart() {
    if (!conflict) return;
    const { dishId, name } = conflict;
    setConflict(null);
    add(dishId, name, true);
  }

  const ui = conflict && <ReplaceCartDialog conflict={conflict.details} onYes={replaceCart} onNo={() => setConflict(null)} />;
  return { add, setQty, qtyOf, ui };
}
