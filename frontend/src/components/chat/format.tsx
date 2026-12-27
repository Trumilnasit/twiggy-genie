import type { ReactNode } from "react";
export const money = (n: number) => `₹${n.toLocaleString("en-IN")}`;
const INLINE = /(\*\*.+?\*\*|`[^`]+`|\*[^*\s][^*]*?\*)/g;
/** **bold**, *italic* and `code` become real elements; the markers never show. */
const inline = (text: string): ReactNode[] =>
  text.split(INLINE).map((part, i) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) return <strong key={i}>{part.slice(2, -2)}</strong>;
    if (part.startsWith("`") && part.endsWith("`") && part.length > 2) return <code key={i} className="rounded bg-stone-100 px-1 text-[0.85em]">{part.slice(1, -1)}</code>;
    if (part.startsWith("*") && part.endsWith("*") && part.length > 2) return <em key={i}>{part.slice(1, -1)}</em>;
    return part;
  });
const BULLET = /^\s*[-*•]\s+(.*)$/;
const NUMBERED = /^\s*\d+[.)]\s+(.*)$/;
const HEADING = /^\s{0,3}#{1,6}\s+(.*)$/;
const FENCE = /^\s*```/;
/**
 * Small, safe markdown subset: paragraphs, headings (shown bold), bullet/numbered lists,
 * **bold**, *italic*, and fenced code shown as plain preformatted text. Never injects HTML.
 */
export function RichText({ text }: { text: string }) {
  const blocks: ReactNode[] = [];
  let items: string[] = [];
  let ordered = false;
  let code: string[] | null = null;
  const flush = () => {
    if (!items.length) return;
    const Tag = ordered ? "ol" : "ul";
    blocks.push(
      <Tag key={blocks.length} className={`space-y-1 pl-5 ${ordered ? "list-decimal" : "list-disc"}`}>
        {items.map((it, i) => <li key={i}>{inline(it)}</li>)}
      </Tag>,
    );
    items = [];
  };
  const flushCode = () => {
    if (code === null) return;
    blocks.push(<pre key={blocks.length} className="overflow-x-auto whitespace-pre rounded-lg bg-stone-100 p-3 text-xs">{code.join("\n")}</pre>);
    code = null;
  };
  for (const line of text.split("\n")) {
    if (FENCE.test(line)) {
      if (code === null) { flush(); code = []; } else flushCode();
      continue;
    }
    if (code !== null) { code.push(line); continue; }
    const heading = HEADING.exec(line);
    const b = BULLET.exec(line);
    const n = NUMBERED.exec(line);
    const match = b ?? n;
    if (match) {
      if (items.length && ordered !== !!n) flush();
      ordered = !!n;
      items.push(match[1]);
    } else {
      flush();
      if (heading) blocks.push(<p key={blocks.length} className="font-semibold">{inline(heading[1])}</p>);
      else if (line.trim()) blocks.push(<p key={blocks.length}>{inline(line)}</p>);
    }
  }
  flush();
  flushCode();
  return <div className="space-y-2 break-words leading-relaxed">{blocks}</div>;
}
