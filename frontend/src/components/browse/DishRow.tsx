import { Clock, Star } from "lucide-react";
import type { Dish } from "../../api/client";
import { allergenLabel } from "../../api/extra";
import { Badge, SpiceMeter, VegMark, cn } from "../../ui";
import AddControl from "./AddControl";

interface Props {
  dish: Dish & { safe?: boolean; reasons?: string[] };
  quantity?: number;
  onAdd: () => void;
  onSetQty?: (quantity: number) => void;
  disabled?: boolean;
}

/** One menu line. Unsafe dishes are dimmed, say why, and cannot be added. */
export default function DishRow({ dish, quantity = 0, onAdd, onSetQty = () => {}, disabled }: Props) {
  const unsafe = dish.safe === false;
  return (
    <li className="flex items-start justify-between gap-4 py-4">
      <div className={cn("min-w-0 space-y-1.5", unsafe && "opacity-60")}>
        <p className="flex items-center gap-2 font-medium text-stone-900">
          <VegMark type={dish.veg_type} />
          {dish.name}
        </p>
        <p className="text-sm font-semibold text-stone-800">₹{dish.price}</p>
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-stone-500">
          <SpiceMeter level={dish.spice_level} className="[&_svg]:size-3.5" />
          <span className="flex items-center gap-1"><Star className="size-3.5 fill-amber-400 text-amber-400" aria-hidden />{dish.rating}</span>
          <span className="flex items-center gap-1"><Clock className="size-3.5" aria-hidden />{dish.eta_minutes} min</span>
        </div>
        {dish.allergens.length > 0 && (
          <div className="flex flex-wrap gap-1.5" aria-label="Contains">
            {dish.allergens.map((a) => <Badge key={a} tone={unsafe ? "danger" : "warning"}>{allergenLabel(a)}</Badge>)}
          </div>
        )}
      </div>
      <div className="flex shrink-0 flex-col items-end gap-2">
        <AddControl name={dish.name} quantity={unsafe ? 0 : quantity} disabled={unsafe || disabled} onAdd={onAdd} onSetQty={onSetQty} />
        {unsafe && (
          <p className="max-w-40 text-right text-xs font-medium text-red-700">
            Not suitable: {(dish.reasons ?? []).join(" ")}
          </p>
        )}
      </div>
    </li>
  );
}
