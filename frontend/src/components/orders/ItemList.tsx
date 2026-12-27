import { VegMark } from "../../ui";
import { rupees, type OrderItem } from "./model";
export function ItemList({ items }: { items: OrderItem[] }) {
  return (
    <ul className="divide-y divide-stone-100 text-sm">
      {items.map((i) => (
        <li key={i.dish_id} className="flex items-center gap-2 py-2">
          {i.veg_type ? <VegMark type={i.veg_type} /> : <span aria-hidden className="size-1.5 shrink-0 rounded-full bg-stone-300" />}
          <span className="min-w-0 flex-1 truncate text-stone-800">{i.name}</span>
          <span className="text-stone-500">× {i.quantity}</span>
          <span className="w-16 text-right font-medium text-stone-900">{rupees(i.price * i.quantity)}</span>
        </li>
      ))}
    </ul>
  );
}
