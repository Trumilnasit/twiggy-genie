import { Minus, Plus, Trash2 } from "lucide-react";
import { MAX_LINE_QUANTITY } from "../../cart/CartContext";

const BTN = "grid size-8 place-items-center rounded-lg text-stone-700 transition hover:bg-stone-100 disabled:cursor-not-allowed disabled:opacity-40";

/** − / + control; the minus button becomes a remove button at quantity 1. */
export function QuantityStepper({ name, quantity, onChange }: { name: string; quantity: number; onChange: (quantity: number) => void }) {
  return (
    <div className="inline-flex items-center rounded-control border border-stone-300 bg-white">
      <button onClick={() => onChange(quantity - 1)} aria-label={quantity <= 1 ? `Remove ${name}` : `Decrease quantity of ${name}`} className={BTN}>
        {quantity <= 1 ? <Trash2 className="size-4 text-red-600" aria-hidden /> : <Minus className="size-4" aria-hidden />}
      </button>
      <span aria-live="polite" className="min-w-7 text-center text-sm font-semibold tabular-nums">{quantity}</span>
      <button onClick={() => onChange(quantity + 1)} disabled={quantity >= MAX_LINE_QUANTITY} aria-label={`Increase quantity of ${name}`} className={BTN}>
        <Plus className="size-4" aria-hidden />
      </button>
    </div>
  );
}
