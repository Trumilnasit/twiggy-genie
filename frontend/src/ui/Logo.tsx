import { Sprout } from "lucide-react";
import { cn } from "./cn";

export function Logo({ light, className }: { light?: boolean; className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-2.5", className)}>
      <span className={cn("grid size-9 place-items-center rounded-xl", light ? "bg-white/20 text-white" : "bg-gradient-to-br from-brand-500 to-accent-500 text-white")}>
        <Sprout className="size-5" aria-hidden />
      </span>
      <span className={cn("text-xl font-bold tracking-tight", light ? "text-white" : "text-stone-900")}>Twiggy</span>
    </span>
  );
}
