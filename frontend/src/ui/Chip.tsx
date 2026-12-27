import type { ButtonHTMLAttributes, ReactNode } from "react";
import { Check, type LucideIcon } from "lucide-react";
import { cn } from "./cn";

interface SelectableProps extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, "onChange"> {
  selected: boolean;
}

/** Toggle chip: <Chip selected={on} onClick={toggle} icon={Milk}>Dairy</Chip>. Exposes aria-pressed. */
export function Chip({ selected, icon: Icon, className, children, ...rest }: SelectableProps & { icon?: LucideIcon }) {
  return (
    <button
      type="button"
      aria-pressed={selected}
      className={cn(
        "inline-flex items-center gap-2 rounded-full border px-4 py-2 text-sm font-medium transition",
        selected ? "border-brand-500 bg-brand-50 text-brand-700 ring-2 ring-brand-100" : "border-stone-300 bg-white text-stone-700 hover:border-stone-400",
        className,
      )}
      {...rest}
    >
      {Icon && <Icon className="size-4" aria-hidden />}
      {children}
    </button>
  );
}

/** Large selectable card for single-choice questions. Exposes aria-pressed. */
export function SelectCard({
  selected, icon: Icon, title, description, adornment, className, ...rest
}: SelectableProps & { icon?: LucideIcon; title: string; description?: string; adornment?: ReactNode }) {
  return (
    <button
      type="button"
      aria-pressed={selected}
      className={cn(
        "relative flex w-full items-start gap-3 rounded-card border bg-white p-4 text-left transition hover:shadow-soft",
        selected ? "border-brand-500 ring-4 ring-brand-100" : "border-stone-200 hover:border-stone-300",
        className,
      )}
      {...rest}
    >
      {Icon && (
        <span className={cn("grid size-10 shrink-0 place-items-center rounded-xl", selected ? "bg-brand-100 text-brand-700" : "bg-stone-100 text-stone-600")}>
          <Icon className="size-5" aria-hidden />
        </span>
      )}
      <span className="min-w-0 flex-1">
        <span className="flex items-center gap-2 font-semibold text-stone-900">{adornment}{title}</span>
        {description && <span className="mt-0.5 block text-sm text-stone-500">{description}</span>}
      </span>
      {selected && <Check className="size-5 shrink-0 text-brand-600" aria-hidden />}
    </button>
  );
}
