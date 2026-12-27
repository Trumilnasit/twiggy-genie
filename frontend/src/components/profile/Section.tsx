import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";
import { Card } from "../../ui";
export function Section({ icon: Icon, title, description, children }: { icon: LucideIcon; title: string; description?: string; children: ReactNode }) {
  return (
    <Card className="p-5 sm:p-6" role="region" aria-label={title}>
      <div className="mb-4 flex items-start gap-3">
        <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-brand-50 text-brand-600"><Icon className="size-5" aria-hidden /></span>
        <div>
          <h2 className="text-base font-semibold text-stone-900">{title}</h2>
          {description && <p className="text-sm text-stone-500">{description}</p>}
        </div>
      </div>
      {children}
    </Card>
  );
}
export const FieldError = ({ message }: { message?: string }) =>
  message ? <p role="alert" className="mt-2 text-sm text-red-600">{message}</p> : null;
