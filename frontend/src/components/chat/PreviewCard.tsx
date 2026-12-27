import { Clock, MapPin, ShieldAlert, TriangleAlert, Wallet } from "lucide-react";
import type { Preview } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";
import { Badge, Button, Card, VegMark, cn } from "../../ui";
import { money } from "./format";
interface Props {
  preview: Preview;
  active: boolean;
  busy?: boolean;
  secondStep: boolean;
  onConfirm: () => void;
  onChange: () => void;
  onCancel: () => void;
}
const WARNING_STYLE = { OVER_BUDGET: "border-amber-300 bg-amber-50 text-amber-900", HIGH_VALUE: "border-red-300 bg-red-50 text-red-800" } as const;
function warningText(code: string, preview: Preview): string {
  if (code === "OVER_BUDGET") return `This is ${money(preview.over_budget_by ?? 0)} above your usual budget.`;
  if (code === "HIGH_VALUE") return "This is a high-value order (above ₹2,000).";
  return code;
}
export default function PreviewCard({ preview, active, busy = false, secondStep, onConfirm, onChange, onCancel }: Props) {
  const { user } = useAuth();
  const expires = new Date(preview.expires_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  const disabled = !active || busy;
  return (
    <Card aria-label="Order preview" role="region" className={cn("overflow-hidden", !active && "opacity-70")}>
      <div className="flex items-center justify-between gap-2 border-b border-dashed border-stone-300 bg-stone-50 px-4 py-3">
        <div className="min-w-0">
          <p className="text-xs font-medium uppercase tracking-wide text-stone-500">Order summary</p>
          <h3 className="truncate font-semibold text-stone-900">{preview.restaurant.name}</h3>
        </div>
        <Badge tone="brand"><Clock className="size-3" aria-hidden />About {preview.eta_minutes} min</Badge>
      </div>
      <div className="space-y-3 px-4 py-3 text-sm">
        <ul className="space-y-2">
          {preview.lines.map((l) => (
            <li key={l.dish_id} className="flex items-start gap-2">
              {l.veg_type && <VegMark type={l.veg_type} className="mt-0.5" />}
              <span className="min-w-0 flex-1 break-words">{l.name}<span className="text-stone-500"> · {l.quantity} × {money(l.price)}</span></span>
              <span className="font-medium">{money(l.line_total)}</span>
            </li>
          ))}
        </ul>
        <p className="flex justify-between border-t border-dashed border-stone-300 pt-3 text-base font-semibold">
          <span>Total</span><span>{money(preview.total)}</span>
        </p>
        <div className="space-y-1 text-stone-600">
          <p className="flex items-start gap-2"><MapPin className="mt-0.5 size-4 shrink-0" aria-hidden /><span>Deliver to {user?.name ? <strong>{user.name}</strong> : "you"}, {preview.address}</span></p>
          <p className="flex items-center gap-2"><Wallet className="size-4 shrink-0" aria-hidden />Pay on delivery</p>
        </div>
        {preview.warnings.map((w) => (
          <p key={w} role="alert" className={cn("flex items-start gap-2 rounded-xl border px-3 py-2", WARNING_STYLE[w as keyof typeof WARNING_STYLE] ?? WARNING_STYLE.OVER_BUDGET)}>
            <TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden />{warningText(w, preview)}
          </p>
        ))}
        {active && secondStep && (
          <p className="flex items-start gap-2 rounded-xl border border-amber-400 bg-amber-100 px-3 py-2 font-semibold text-amber-900">
            <ShieldAlert className="mt-0.5 size-4 shrink-0" aria-hidden />Please confirm once more to place this order despite the warnings above.
          </p>
        )}
        <div className="flex flex-wrap items-center gap-2 pt-1">
          <Button disabled={disabled} onClick={onConfirm}>{secondStep ? "Yes, place this order" : "Confirm order"}</Button>
          <Button variant="secondary" disabled={disabled} onClick={onChange}>Change</Button>
          <Button variant="ghost" disabled={disabled} onClick={onCancel} className="text-red-700 hover:bg-red-50">Cancel</Button>
        </div>
        <p className="text-xs text-stone-500">{active ? `Valid until ${expires}` : "This summary is no longer active."}</p>
      </div>
    </Card>
  );
}
