import { Minus, Plus } from "lucide-react";
import { MAX_DISH_QUANTITY } from "../../api/extra";
import { cn } from "../../ui";

interface Props {
  name: string;
  quantity: number;
  disabled?: boolean;
  compact?: boolean;
  onAdd: () => void;
  onSetQty: (quantity: number) => void;
}

const BUTTON = "grid place-items-center transition disabled:cursor-not-allowed disabled:opacity-40";

/** "Add" button that turns into a − / + stepper once the dish is in the cart. */
export default function AddControl({ name, quantity, disabled, compact, onAdd, onSetQty }: Props) {
  if (quantity === 0) {
    return compact ? (
      <button type="button" aria-label={`Add ${name}`} disabled={disabled} onClick={onAdd}
        className={cn(BUTTON, "size-9 rounded-full border border-brand-600 text-brand-700 hover:bg-brand-50")}>
        <Plus className="size-4" aria-hidden />
      </button>
    ) : (
      <button type="button" aria-label={`Add ${name}`} disabled={disabled} onClick={onAdd}
        className={cn(BUTTON, "h-10 min-w-24 rounded-control border border-brand-600 bg-white px-5 text-sm font-semibold text-brand-700 hover:bg-brand-50")}>
        Add
      </button>
    );
  }
  return (
    <div role="group" aria-label={`Quantity of ${name}`} className="flex h-9 items-center rounded-full bg-brand-600 text-white sm:h-10">
      <button type="button" aria-label={`Remove one ${name}`} onClick={() => onSetQty(quantity - 1)} className={cn(BUTTON, "size-9 rounded-full hover:bg-brand-700 sm:size-10")}>
        <Minus className="size-4" aria-hidden />
      </button>
      <span aria-live="polite" className="min-w-6 text-center text-sm font-semibold">{quantity}</span>
      <button type="button" aria-label={`Add one more ${name}`} disabled={quantity >= MAX_DISH_QUANTITY} title={quantity >= MAX_DISH_QUANTITY ? `Max ${MAX_DISH_QUANTITY} per dish` : undefined}
        onClick={() => onSetQty(quantity + 1)} className={cn(BUTTON, "size-9 rounded-full hover:bg-brand-700 sm:size-10")}>
        <Plus className="size-4" aria-hidden />
      </button>
    </div>
  );
}
