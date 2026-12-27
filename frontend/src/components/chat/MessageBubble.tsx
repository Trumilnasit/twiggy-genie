import { Sparkles } from "lucide-react";
import type { ChatMessage } from "../../api/chatTypes";
import ActivityStrip from "./ActivityStrip";
import CartAddedCard from "./CartAddedCard";
import GroupInviteCard from "./GroupInviteCard";
import { RichText } from "./format";
import { OrderPlacedCard } from "./OrderTracker";
import PreviewCard from "./PreviewCard";
export interface CardActions {
  activePreviewId: string | null;
  busy: boolean;
  secondStep: boolean;
  onConfirm: (confirmationId: string) => void;
  onChange: () => void;
  onCancel: (confirmationId: string) => void;
}
interface Props extends CardActions {
  message: ChatMessage;
  pending: boolean;
}
const timeOf = (at: number) => new Date(at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
export function TypingDots() {
  return (
    <span role="status" className="inline-flex items-center gap-1 px-1 py-1">
      <span className="sr-only">Genie is typing</span>
      {[0, 150, 300].map((d) => <span key={d} aria-hidden className="size-1.5 animate-bounce rounded-full bg-stone-400" style={{ animationDelay: `${d}ms` }} />)}
    </span>
  );
}
export default function MessageBubble({ message, pending, ...cards }: Props) {
  if (message.role === "status") {
    return <p className="mx-auto w-fit rounded-full bg-stone-100 px-3 py-1 text-center text-xs text-stone-600">{message.text}</p>;
  }
  const time = timeOf(message.at);
  if (message.role === "user") {
    return (
      <div className="ml-auto flex max-w-[85%] animate-rise flex-col items-end gap-0.5">
        <div className="whitespace-pre-wrap break-words rounded-2xl rounded-br-md bg-gradient-to-r from-brand-600 to-accent-500 px-4 py-2.5 text-white shadow-sm">{message.text}</div>
        <span className="text-[11px] text-stone-400">{time}</span>
      </div>
    );
  }
  const { preview, order, cart, group } = message;
  const showCart = cart && cart.lines.length > 0 && message.traces.some((t) => t.tool === "add_to_cart" && t.ok);
  return (
    <div className="flex animate-rise items-start gap-3">
      <span className="mt-0.5 grid size-8 shrink-0 place-items-center rounded-full bg-gradient-to-br from-brand-500 to-accent-500 text-white" aria-hidden><Sparkles className="size-4" /></span>
      <div className="min-w-0 max-w-[90%] flex-1 space-y-2">
        <ActivityStrip traces={message.traces} />
        {message.text && (
          <div className="rounded-2xl rounded-tl-md border border-stone-200 bg-white px-4 py-2.5 text-sm shadow-sm"><RichText text={message.text} /></div>
        )}
        {pending && !message.text && <div className="w-fit rounded-2xl border border-stone-200 bg-white px-3 shadow-sm"><TypingDots /></div>}
        {showCart && <CartAddedCard cart={cart} />}
        {preview && (
          <PreviewCard
            preview={preview}
            active={preview.confirmation_id === cards.activePreviewId}
            busy={cards.busy}
            secondStep={cards.secondStep}
            onConfirm={() => cards.onConfirm(preview.confirmation_id)}
            onChange={cards.onChange}
            onCancel={() => cards.onCancel(preview.confirmation_id)}
          />
        )}
        {order && <OrderPlacedCard order={order} />}
        {group && <GroupInviteCard group={group} />}
        <p className="text-[11px] text-stone-400">{time}</p>
      </div>
    </div>
  );
}
