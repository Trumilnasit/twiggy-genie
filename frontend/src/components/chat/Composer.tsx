import { useEffect, type KeyboardEvent, type Ref } from "react";
import { SendHorizontal } from "lucide-react";
import { Button } from "../../ui";
interface Props {
  value: string;
  placeholder: string;
  busy: boolean;
  inputRef: Ref<HTMLTextAreaElement> & { current: HTMLTextAreaElement | null };
  onChange: (value: string) => void;
  onSend: () => void;
}
/** Rounded, auto-growing composer. Enter sends, Shift+Enter inserts a newline. */
export default function Composer({ value, placeholder, busy, inputRef, onChange, onSend }: Props) {
  useEffect(() => {
    const el = inputRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 144)}px`;
  }, [value, inputRef]);
  const onKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      onSend();
    }
  };
  return (
    <form
      onSubmit={(e) => { e.preventDefault(); onSend(); }}
      className="flex items-end gap-2 rounded-3xl border border-stone-300 bg-white p-2 shadow-soft focus-within:border-brand-500 focus-within:ring-4 focus-within:ring-brand-100"
    >
      <textarea
        ref={inputRef}
        rows={1}
        value={value}
        readOnly={busy}
        placeholder={placeholder}
        aria-label="Message"
        onKeyDown={onKeyDown}
        onChange={(e) => onChange(e.target.value)}
        className="max-h-36 min-w-0 flex-1 resize-none bg-transparent px-3 py-2 text-sm placeholder:text-stone-400 focus:outline-none"
      />
      <Button type="submit" loading={busy} disabled={!value.trim()} aria-label="Send message" className="size-10 shrink-0 !rounded-full !p-0">
        {!busy && <SendHorizontal className="size-4" aria-hidden />}
      </Button>
    </form>
  );
}
