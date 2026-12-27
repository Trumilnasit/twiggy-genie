import { useCallback, useEffect, useState } from "react";
import { api } from "../../api/client";
import { friendlyError } from "../../api/errors";
import { connectEvents } from "../../api/sse";
import { TERMINAL, type ActiveOrder, type HistoryOrder } from "./model";
const REFRESH_MS = 30000;
/** Active and past orders, kept live by the events stream plus a slow refresh as a safety net. */
export function useOrders() {
  const [active, setActive] = useState<ActiveOrder[]>([]);
  const [history, setHistory] = useState<HistoryOrder[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [error, setError] = useState("");
  const load = useCallback(async () => {
    try {
      const [a, all] = await Promise.all([
        api.get<{ active_orders: ActiveOrder[] }>("/api/orders/active"),
        api.get<{ orders: HistoryOrder[] }>("/api/orders"),
      ]);
      const past = all.orders.filter((o) => TERMINAL.includes(o.status)).sort((x, y) => y.placed_at.localeCompare(x.placed_at));
      setActive(a.active_orders.sort((x, y) => y.placed_at.localeCompare(x.placed_at)));
      setError("");
      setHistory(past);
    } catch (e) {
      setError(friendlyError(e, "We couldn't load your orders."));
    } finally {
      setLoaded(true);
    }
  }, []);
  const hasActive = active.length > 0;
  useEffect(() => {
    void load();
    return connectEvents(({ event, data }) => {
      if (event !== "order_status") return;
      const order = data as ActiveOrder;
      if (TERMINAL.includes(order.status)) return void load();
      setActive((cur) => (cur.some((o) => o.order_id === order.order_id)
        ? cur.map((o) => (o.order_id === order.order_id ? order : o))
        : [order, ...cur]));
    });
  }, [load]);
  useEffect(() => {
    if (!hasActive) return;
    const timer = setInterval(() => void load(), REFRESH_MS);
    const onVisible = () => document.visibilityState === "visible" && void load();
    document.addEventListener("visibilitychange", onVisible);
    return () => { clearInterval(timer); document.removeEventListener("visibilitychange", onVisible); };
  }, [hasActive, load]);
  return { active, history, loaded, error, reload: load };
}
