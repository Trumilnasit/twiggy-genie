import { useState } from "react";
import { Check, Copy } from "lucide-react";
import { Button, useToast } from "../../ui";
/** Copies text to the clipboard; tells the user when the browser refuses. */
export function CopyButton({ text, label }: { text: string; label: string }) {
  const toast = useToast();
  const [done, setDone] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setDone(true);
      setTimeout(() => setDone(false), 2000);
    } catch {
      toast("Couldn't copy automatically. Select the text and copy it.", "error");
    }
  };
  return (
    <Button variant="secondary" size="sm" aria-label={label} onClick={() => void copy()}>
      {done ? <Check className="size-4 text-green-600" aria-hidden /> : <Copy className="size-4" aria-hidden />}
      {done ? "Copied" : "Copy"}
    </Button>
  );
}
export function CodeBlock({ code, label }: { code: string; label: string }) {
  return (
    <div className="overflow-hidden rounded-control bg-stone-900">
      <div className="flex items-center justify-between gap-2 border-b border-white/10 px-3 py-2">
        <span className="text-xs font-medium text-stone-400">{label}</span>
        <CopyButton text={code} label={`Copy ${label}`} />
      </div>
      <pre className="overflow-x-auto p-3 text-xs leading-relaxed text-stone-100"><code>{code}</code></pre>
    </div>
  );
}
