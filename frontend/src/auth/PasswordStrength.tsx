import { Check, Circle } from "lucide-react";
import { cn } from "../ui";
import { PASSWORD_RULES, STRENGTH_LABELS, passwordStrength } from "./validation";

const BAR = ["bg-stone-200", "bg-red-500", "bg-amber-500", "bg-lime-500", "bg-green-600"];

/** Strength meter plus a live checklist of the password rules. */
export function PasswordStrength({ password }: { password: string }) {
  const score = passwordStrength(password);
  return (
    <div className="space-y-2" aria-live="polite">
      <div className="flex items-center gap-3">
        <div className="flex flex-1 gap-1" aria-hidden>
          {[1, 2, 3, 4].map((n) => <span key={n} className={cn("h-1.5 flex-1 rounded-full transition-colors", n <= score ? BAR[score] : "bg-stone-200")} />)}
        </div>
        <span className="w-12 text-xs font-medium text-stone-600">{STRENGTH_LABELS[score]}</span>
      </div>
      <ul className="space-y-1">
        {PASSWORD_RULES.map((r) => {
          const ok = r.test(password);
          return (
            <li key={r.id} data-met={ok} className={cn("flex items-center gap-2 text-sm", ok ? "text-green-700" : "text-stone-500")}>
              {ok ? <Check className="size-4" aria-hidden /> : <Circle className="size-3 ml-0.5" aria-hidden />}
              {r.label}
              <span className="sr-only">{ok ? "(met)" : "(not met)"}</span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
