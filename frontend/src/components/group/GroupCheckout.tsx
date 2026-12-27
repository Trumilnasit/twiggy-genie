import { useState } from "react";
import { Timer } from "lucide-react";
import { ApiError, type Preview } from "../../api/client";
import { friendlyError } from "../../api/errors";
import { Button, Card, VegMark } from "../../ui";
import { DeliveryAddress } from "../cart/DeliveryAddress";
import { WarningChecks } from "../cart/WarningChecks";
import { formatClock, useCountdown } from "../cart/useCountdown";
import { groupApi, type Group, type GroupReview, type PlacedGroupOrder } from "./api";

interface Props {
  group: Group;
  review: GroupReview;
  onChange: (group: Group) => void;
  onPlaced: (order: PlacedGroupOrder) => void;
  onError: (message: string) => void;
}

/** Host-only review of the whole group order. Placing needs the review's confirmation and every notice ticked. */
export default function GroupCheckout({ group, review, onChange, onPlaced, onError }: Props) {
  const [ticked, setTicked] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const refresh = async () => {
    setTicked([]);
    try { onChange(await groupApi.checkout(group.id)); } catch (e) { onError(friendlyError(e)); }
  };
  const secondsLeft = useCountdown(review.expires_at, refresh);
  const allTicked = review.warnings.every((w) => ticked.includes(w));
  const toggle = (code: string) => setTicked((t) => (t.includes(code) ? t.filter((c) => c !== code) : [...t, code]));

  async function place() {
    setBusy(true);
    try {
      onPlaced(await groupApi.place(group.id, review.confirmation_id, review.warnings));
    } catch (e) {
      if (e instanceof ApiError && ["CONFIRMATION_EXPIRED", "CONFIRMATION_NOT_FOUND", "GROUP_CHANGED"].includes(e.code)) {
        onError("The order changed or the review timed out, so we refreshed it. Please check it again.");
        await refresh();
      } else onError(friendlyError(e));
    } finally {
      setBusy(false);
    }
  }

  async function backToEditing() {
    try { onChange(await groupApi.reopen(group.id)); } catch (e) { onError(friendlyError(e)); }
  }

  return (
    <Card className="space-y-5 p-5 sm:p-6">
      <div>
        <h2 className="text-lg font-semibold">Review the group order</h2>
        <p className="text-sm text-stone-500">From {review.restaurant.name}{review.eta_minutes ? ` · arrives in about ${review.eta_minutes} min` : ""}</p>
      </div>
      <ul className="divide-y divide-stone-100">
        {review.lines.map((l) => (
          <li key={l.dish_id} className="flex justify-between gap-3 py-2.5 text-sm">
            <span className="flex items-center gap-2">{l.veg_type && <VegMark type={l.veg_type} />}{l.quantity} × {l.name}</span>
            <span className="font-medium tabular-nums">₹{l.line_total}</span>
          </li>
        ))}
      </ul>
      <div className="flex justify-between border-t border-stone-200 pt-3 text-base font-semibold"><span>Total</span><span>₹{review.total}</span></div>
      <DeliveryAddress address={review.address} />
      <p className="rounded-control bg-stone-100 px-4 py-2.5 text-sm text-stone-700">Pay on delivery. Friends can't change their picks while you review.</p>
      <WarningChecks preview={{ ...review, over_budget_by: 0 } as unknown as Preview} ticked={ticked} onToggle={toggle} />
      <p className="flex items-center gap-1.5 text-xs text-stone-500"><Timer className="size-3.5" aria-hidden />This review is valid for {formatClock(secondsLeft)}</p>
      <div className="flex flex-wrap justify-between gap-2">
        <Button variant="secondary" onClick={backToEditing}>Back to editing</Button>
        <Button onClick={place} disabled={!allTicked} loading={busy}>Place group order</Button>
      </div>
    </Card>
  );
}
