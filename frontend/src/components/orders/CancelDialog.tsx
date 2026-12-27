import { useState } from "react";
import { api } from "../../api/client";
import { friendlyError } from "../../api/errors";
import { Button, Modal, useToast } from "../../ui";
import { shortId, type ActiveOrder } from "./model";
interface Props {
  order: ActiveOrder | null;
  onClose: () => void;
  onDone: () => void;
}
/** Asks before cancelling. A rejection from the server (e.g. already out for delivery) is shown in the dialog. */
export function CancelDialog({ order, onClose, onDone }: Props) {
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const close = () => { setError(""); onClose(); };
  const confirm = async () => {
    if (!order) return;
    setBusy(true);
    try {
      await api.post(`/api/orders/${order.order_id}/cancel`);
      toast("Your order was cancelled.", "success");
      setError("");
      onClose();
    } catch (e) {
      setError(friendlyError(e, "We couldn't cancel this order."));
    } finally {
      setBusy(false);
      onDone();
    }
  };
  return (
    <Modal open={order !== null} onClose={close} title="Cancel this order?">
      {order && (
        <div className="space-y-4">
          <p className="text-sm text-stone-600">{order.restaurant.name} · {shortId(order.order_id)}. The restaurant will stop working on it.</p>
          {error && <p role="alert" className="rounded-control bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={close}>Keep order</Button>
            <Button variant="danger" loading={busy} onClick={confirm}>Yes, cancel order</Button>
          </div>
        </div>
      )}
    </Modal>
  );
}
