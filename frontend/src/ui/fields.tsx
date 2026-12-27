import { useId, useState, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from "react";
import { Eye, EyeOff, type LucideIcon } from "lucide-react";
import { cn } from "./cn";

const CONTROL =
  "w-full rounded-control border bg-white px-3.5 py-2.5 text-sm text-stone-900 placeholder:text-stone-400 transition focus:border-brand-500 focus:outline-none focus:ring-4 focus:ring-brand-100 disabled:bg-stone-100";

interface FieldProps {
  label: string;
  hint?: ReactNode;
  error?: string | null;
}

function Field({ id, label, hint, error, children }: FieldProps & { id: string; children: ReactNode }) {
  return (
    <div className="space-y-1.5">
      <label htmlFor={id} className="block text-sm font-medium text-stone-700">{label}</label>
      {children}
      {error ? (
        <p id={`${id}-msg`} className="text-sm text-red-600">{error}</p>
      ) : hint ? (
        <div id={`${id}-msg`} className="text-sm text-stone-500">{hint}</div>
      ) : null}
    </div>
  );
}

const describe = (id: string, error?: string | null, hint?: ReactNode) => ({
  "aria-invalid": error ? true : undefined,
  "aria-describedby": error || hint ? `${id}-msg` : undefined,
});
const borderFor = (error?: string | null) => (error ? "border-red-400" : "border-stone-300");

export interface InputProps extends InputHTMLAttributes<HTMLInputElement>, FieldProps {
  icon?: LucideIcon;
}

/** Labelled text input. type="password" gets a show/hide toggle automatically. */
export function Input({ label, hint, error, icon: Icon, type = "text", className, id: given, ...rest }: InputProps) {
  const generated = useId();
  const id = given ?? generated;
  const [shown, setShown] = useState(false);
  const isPassword = type === "password";
  return (
    <Field id={id} label={label} hint={hint} error={error}>
      <div className="relative">
        {Icon && <Icon className="pointer-events-none absolute left-3.5 top-1/2 size-4 -translate-y-1/2 text-stone-400" aria-hidden />}
        <input
          id={id}
          type={isPassword && shown ? "text" : type}
          className={cn(CONTROL, borderFor(error), Icon && "pl-10", isPassword && "pr-11", className)}
          {...describe(id, error, hint)}
          {...rest}
        />
        {isPassword && (
          <button
            type="button"
            onClick={() => setShown((s) => !s)}
            aria-label={shown ? "Hide password" : "Show password"}
            className="absolute right-2 top-1/2 grid size-8 -translate-y-1/2 place-items-center rounded-lg text-stone-500 hover:bg-stone-100"
          >
            {shown ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
          </button>
        )}
      </div>
    </Field>
  );
}

export interface SelectProps extends SelectHTMLAttributes<HTMLSelectElement>, FieldProps {}

export function Select({ label, hint, error, className, id: given, children, ...rest }: SelectProps) {
  const generated = useId();
  const id = given ?? generated;
  return (
    <Field id={id} label={label} hint={hint} error={error}>
      <select id={id} className={cn(CONTROL, borderFor(error), className)} {...describe(id, error, hint)} {...rest}>{children}</select>
    </Field>
  );
}

export interface TextareaProps extends TextareaHTMLAttributes<HTMLTextAreaElement>, FieldProps {}

export function Textarea({ label, hint, error, className, id: given, ...rest }: TextareaProps) {
  const generated = useId();
  const id = given ?? generated;
  return (
    <Field id={id} label={label} hint={hint} error={error}>
      <textarea id={id} rows={3} className={cn(CONTROL, borderFor(error), "resize-none", className)} {...describe(id, error, hint)} {...rest} />
    </Field>
  );
}
