import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";
import { AlertCircle, CheckCircle2, Info, X } from "lucide-react";
import { cn } from "./cn";

type Tone = "info" | "success" | "error";
interface ToastItem { id: number; message: string; tone: Tone }
type Notify = (message: string, tone?: Tone) => void;

const ToastContext = createContext<Notify | null>(null);
const ICONS = { info: Info, success: CheckCircle2, error: AlertCircle };
const STYLES = { info: "text-stone-700", success: "text-green-600", error: "text-red-600" };
let nextId = 0;

/** Wrap the app once; call `const toast = useToast(); toast("Saved", "success")`. */
export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);
  const dismiss = useCallback((id: number) => setItems((cur) => cur.filter((t) => t.id !== id)), []);
  const notify = useCallback<Notify>((message, tone = "info") => {
    const id = ++nextId;
    setItems((cur) => [...cur, { id, message, tone }]);
    setTimeout(() => dismiss(id), 5000);
  }, [dismiss]);
  const value = useMemo(() => notify, [notify]);

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div aria-label="Notifications" className="pointer-events-none fixed inset-x-0 bottom-20 z-[60] flex flex-col items-center gap-2 px-4 lg:bottom-6">
        {items.map((t) => {
          const Icon = ICONS[t.tone];
          return (
            <div key={t.id} role={t.tone === "error" ? "alert" : "status"} className="pointer-events-auto flex w-full max-w-sm animate-rise items-start gap-3 rounded-card border border-stone-200 bg-white p-3.5 text-sm shadow-soft">
              <Icon className={cn("mt-0.5 size-5 shrink-0", STYLES[t.tone])} aria-hidden />
              <p className="flex-1 text-stone-800">{t.message}</p>
              <button onClick={() => dismiss(t.id)} aria-label="Dismiss" className="text-stone-400 hover:text-stone-700"><X className="size-4" /></button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast(): Notify {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error("useToast must be used inside ToastProvider");
  return ctx;
}
