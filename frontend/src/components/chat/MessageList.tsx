import { useEffect, useRef, useState } from "react";
import { ArrowDown, RotateCcw, TriangleAlert } from "lucide-react";
import type { ChatMessage } from "../../api/chatTypes";
import type { DaySuggestions } from "../../api/chatTypes";
import type { UsualSuggestion } from "../../api/client";
import { Button } from "../../ui";
import EmptyChat from "./EmptyChat";
import MessageBubble, { type CardActions } from "./MessageBubble";
const NEAR_BOTTOM_PX = 80;
interface Props extends CardActions {
  messages: ChatMessage[];
  usual: UsualSuggestion | null;
  day: DaySuggestions | null;
  streaming: boolean;
  error: string | null;
  onPick: (text: string) => void;
  onRetry: () => void;
}
export default function MessageList({ messages, usual, day, streaming, error, onPick, onRetry, ...cards }: Props) {
  const scroller = useRef<HTMLDivElement>(null);
  const stuck = useRef(true);
  const [away, setAway] = useState(false);
  const last = messages.at(-1);
  const jump = () => {
    const el = scroller.current;
    if (el) el.scrollTo?.({ top: el.scrollHeight, behavior: "smooth" });
    stuck.current = true;
    setAway(false);
  };
  const onScroll = () => {
    const el = scroller.current;
    if (!el) return;
    stuck.current = el.scrollHeight - el.scrollTop - el.clientHeight < NEAR_BOTTOM_PX;
    setAway(!stuck.current);
  };
  // Follow new content only while the user is at the bottom; their own message always scrolls.
  useEffect(() => {
    const el = scroller.current;
    if (el && (stuck.current || last?.role === "user")) el.scrollTop = el.scrollHeight;
  }, [messages, error, last?.role]);
  const suggestions = !streaming ? last?.suggestions ?? [] : [];
  return (
    <div className="relative min-h-0 flex-1">
      <div ref={scroller} onScroll={onScroll} role="log" aria-live="polite" aria-label="Conversation" className="h-full space-y-4 overflow-y-auto px-4 py-5 sm:px-6">
        {messages.length === 0 && <EmptyChat usual={usual} day={day} onPick={onPick} />}
        {messages.map((m) => (
          <MessageBubble key={m.id} message={m} pending={streaming && m.id === last?.id} {...cards} />
        ))}
        {suggestions.length > 0 && (
          <div className="flex flex-wrap gap-2 pl-11" aria-label="Quick replies">
            {suggestions.map((s) => (
              <button key={s} type="button" onClick={() => onPick(s)} className="min-h-10 rounded-full border border-brand-300 bg-white px-4 py-1.5 text-sm font-medium text-brand-700 transition hover:bg-brand-50">{s}</button>
            ))}
          </div>
        )}
        {error && (
          <div role="alert" className="flex items-start gap-3 rounded-card border border-red-200 bg-red-50 p-4 text-sm text-red-900">
            <TriangleAlert className="mt-0.5 size-5 shrink-0" aria-hidden />
            <div className="flex-1">
              <p className="font-semibold">Genie is taking a break. Your cart is safe.</p>
              <p className="text-red-800">{error}</p>
              
            </div>
            <Button size="sm" variant="secondary" onClick={onRetry}><RotateCcw className="size-4" aria-hidden />Retry</Button>
          </div>
        )}
      </div>
      {away && (
        <button type="button" onClick={jump} aria-label="Jump to latest" className="absolute bottom-3 left-1/2 flex -translate-x-1/2 items-center gap-1.5 rounded-full border border-stone-300 bg-white px-3 py-1.5 text-xs font-medium shadow-soft hover:bg-stone-50">
          <ArrowDown className="size-3.5" aria-hidden />Jump to latest
        </button>
      )}
    </div>
  );
}
