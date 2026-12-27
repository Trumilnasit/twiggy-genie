import type { ReactNode } from "react";
import { Card } from "../../ui";
export function StepCard({ n, title, description, children }: { n: number; title: string; description: string; children: ReactNode }) {
  return (
    <Card className="p-5 sm:p-6" role="region" aria-label={`Step ${n}: ${title}`}>
      <div className="mb-4 flex items-start gap-3">
        <span aria-hidden className="grid size-8 shrink-0 place-items-center rounded-full bg-gradient-to-br from-brand-500 to-accent-500 text-sm font-bold text-white">{n}</span>
        <div>
          <h2 className="text-base font-semibold text-stone-900">{title}</h2>
          <p className="text-sm text-stone-500">{description}</p>
        </div>
      </div>
      {children}
    </Card>
  );
}
