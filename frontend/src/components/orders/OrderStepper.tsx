import { Check } from "lucide-react";
import { cn } from "../../ui";
import { STEPS } from "./model";
/** Horizontal progress for an order. The current step pulses; finished steps show a tick. */
export function OrderStepper({ status }: { status: string }) {
  const current = STEPS.findIndex((s) => s.status === status);
  return (
    <ol aria-label="Order progress" className="grid grid-cols-5">
      {STEPS.map((s, i) => {
        const done = i < current || (i === current && status === "DELIVERED");
        const active = i === current && !done;
        return (
          <li key={s.status} aria-current={i === current ? "step" : undefined} className="relative flex flex-col items-center gap-2 text-center">
            {i > 0 && <span aria-hidden className={cn("absolute right-1/2 top-3.5 h-0.5 w-full -translate-y-1/2", i <= current ? "bg-green-500" : "bg-stone-200")} />}
            <span className={cn(
              "relative z-10 grid size-7 place-items-center rounded-full text-xs font-semibold",
              done && "bg-green-500 text-white",
              active && "animate-pulse bg-brand-600 text-white ring-4 ring-brand-100",
              !done && !active && "bg-stone-200 text-stone-500",
            )}>
              {done ? <Check className="size-4" aria-hidden /> : i + 1}
            </span>
            <span className={cn("px-0.5 text-[11px] leading-tight sm:text-xs", i === current ? "font-semibold text-stone-900" : "text-stone-500")}>{s.label}</span>
          </li>
        );
      })}
    </ol>
  );
}
