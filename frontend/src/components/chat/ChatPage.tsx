import { useCallback, useEffect, useRef, useState } from "react";
import { ChevronUp, PanelLeft, ShoppingBag } from "lucide-react";
import { DIET_LABELS } from "../../api/extra";
import { chatApi, type Cart, type OrderStatus, type Preview, type UsualSuggestion } from "../../api/client";
import type { ChatMessage, ChatPayload, ChatState, ConversationSummary, DaySuggestions, GroupInvite, PlacedOrder, TraceInfo } from "../../api/chatTypes";
import { connectEvents, streamSSE } from "../../api/sse";
import { useAuth } from "../../auth/AuthContext";
import { notifyCartChanged, useCart } from "../../cart/CartContext";
import { Card, cn } from "../../ui";
import CartPanel from "./CartPanel";
import ConversationSidebar from "./ConversationSidebar";
import { money } from "./format";
import Composer from "./Composer";
import GroupChips from "./GroupChips";
import MessageList from "./MessageList";
import OrderTracker from "./OrderTracker";

const CONVERSATION_KEY = "twiggy_conversation";
const NETWORK_ERROR = "We couldn't reach Genie. Check your connection and try again.";
const REPLY_ERROR = "We couldn't get a reply just now. Please try again.";
const DEFAULT_PLACEHOLDER = "Ask Genie for food, e.g. a veg dinner under ₹300";
let nextId = 1;

export default function ChatPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const { cart } = useCart();
  const [sheetOpen, setSheetOpen] = useState(false);
  const [orders, setOrders] = useState<Record<string, OrderStatus>>({});
  const [chatState, setChatState] = useState<ChatState>("BROWSING");
  const [activePreviewId, setActivePreviewId] = useState<string | null>(null);
  const [streaming, setStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [input, setInput] = useState("");
  const [changing, setChanging] = useState(false);
  const [usual, setUsual] = useState<UsualSuggestion | null>(null);
  const [day, setDay] = useState<DaySuggestions | null>(null);
  const { user } = useAuth();
  const city = user?.city;
  const diet = user?.diet;
  const allergens = (user?.allergens ?? []).join(",");
  const profileSeen = useRef({ city, diet, allergens });
  const conversationId = useRef<string | null>(localStorage.getItem(CONVERSATION_KEY));
  const [activeId, setActiveId] = useState<string | null>(conversationId.current);
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [chatsOpen, setChatsOpen] = useState(false); // slide-over on small screens
  const [chatsCollapsed, setChatsCollapsed] = useState(false); // column on wide screens
  const loadSeq = useRef(0);
  const knownStatus = useRef<Record<string, string>>({});
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const lastSend = useRef<{ payload: ChatPayload; shown: string } | null>(null);

  const addMessage = (m: Omit<ChatMessage, "id" | "traces" | "at"> & { traces?: TraceInfo[] }) => {
    const message = { traces: [], at: Date.now(), ...m, id: nextId++ };
    setMessages((ms) => [...ms, message]);
    return message.id;
  };
  const patch = (id: number, fn: (m: ChatMessage) => ChatMessage) =>
    setMessages((ms) => ms.map((m) => (m.id === id ? fn(m) : m)));

  // Tell the user, in the thread only, when their profile changes mid-conversation.
  useEffect(() => {
    const before = profileSeen.current;
    profileSeen.current = { city, diet, allergens };
    const notes: string[] = [];
    if (city && before.city && city !== before.city) notes.push(`Your delivery city is now ${city}. I'll search there from now on.`);
    if (diet && before.diet && diet !== before.diet) notes.push(`Your diet is now ${DIET_LABELS[diet].toLowerCase()}. I'll only suggest dishes that fit.`);
    if (allergens !== before.allergens) notes.push(allergens ? `Your allergens are now ${allergens.replaceAll("_", " ").replaceAll(",", ", ")}. I'll keep them out of every suggestion.` : "You have no allergens listed now.");
    if (!notes.length) return;
    const added = notes.map((text) => ({ id: nextId++, role: "status" as const, text, traces: [], at: Date.now() }));
    setMessages((ms) => (ms.length ? [...ms, ...added] : ms));
  }, [city, diet, allergens]);
  useEffect(() => {
    chatApi.suggestions().then((d) => setDay(Array.isArray(d?.prompts) ? d : null)).catch(() => setDay(null));
  }, [city]);
  const setActive = (id: string | null) => {
    conversationId.current = id;
    setActiveId(id);
    if (id) localStorage.setItem(CONVERSATION_KEY, id);
    else localStorage.removeItem(CONVERSATION_KEY);
  };
  const refreshConversations = () => {
    chatApi.conversations().then((list) => Array.isArray(list) && setConversations(list)).catch(() => {});
  };
  const clearThread = () => {
    setMessages([]);
    setChatState("BROWSING");
    setActivePreviewId(null);
    setError(null);
    setChanging(false);
    lastSend.current = null;
  };
  // Replaces the thread with the stored history. A slower, older request never overwrites a newer one.
  const openConversation = (id: string, restoring = false) => {
    const seq = ++loadSeq.current;
    setActive(id);
    clearThread();
    setChatsOpen(false);
    chatApi.history(id)
      .then((h) => {
        if (seq !== loadSeq.current) return;
        setChatState(h.state);
        const unique = [...new Map(h.messages.map((m) => [m.id, m])).values()];
        setMessages(unique.map((m) => ({ id: nextId++, serverId: m.id, role: m.role, text: m.content, traces: [], at: Date.now() })));
      })
      .catch(() => {
        if (seq !== loadSeq.current || !restoring) return;
        setActive(null);
      });
  };
  const newChat = async () => {
    if (streaming) return;
    const seq = ++loadSeq.current;
    clearThread();
    setChatsOpen(false);
    try {
      const created = await chatApi.createConversation();
      if (seq === loadSeq.current) setActive(created.id);
    } catch {
      if (seq === loadSeq.current) setActive(null); // the first message will start a conversation
    }
    inputRef.current?.focus();
  };
  const renameConversation = (id: string, title: string) => {
    setConversations((cs) => cs.map((c) => (c.id === id ? { ...c, title } : c)));
    chatApi.renameConversation(id, title).catch(refreshConversations);
  };
  const deleteConversation = (id: string) => {
    chatApi.deleteConversation(id)
      .then(() => {
        setConversations((cs) => cs.filter((c) => c.id !== id));
        if (conversationId.current === id) { loadSeq.current++; setActive(null); clearThread(); }
      })
      .catch(refreshConversations);
  };
  const toggleChats = () => {
    const wide = window.matchMedia?.("(min-width: 1280px)").matches;
    if (wide) setChatsCollapsed((c) => !c);
    else setChatsOpen((o) => !o);
  };
  useEffect(() => {
    chatApi.preferences().then((p) => setUsual(p.suggestion)).catch(() => {});
    const id = conversationId.current;
    if (id) openConversation(id, true);
    refreshConversations();
    return connectEvents(({ event, data }) => {
      if (event !== "order_status") return;
      const order = data as OrderStatus;
      const previous = knownStatus.current[order.order_id];
      knownStatus.current[order.order_id] = order.status;
      setOrders((o) => ({ ...o, [order.order_id]: order }));
      if (previous && previous !== order.status) {
        addMessage({ role: "status", text: `Order ${order.order_id} is now ${order.status.replaceAll("_", " ")}.` });
      }
    });
  }, []);

  useEffect(() => {
    if (!streaming) inputRef.current?.focus();
  }, [streaming]);

  const send = useCallback(async (payload: ChatPayload, shown: string, retry = false) => {
    lastSend.current = { payload, shown };
    setError(null);
    setChanging(false);
    setStreaming(true);
    if (!retry) addMessage({ role: "user", text: shown });
    const id = addMessage({ role: "assistant", text: "" });
    const handle = (event: string, data: unknown) => {
      switch (event) {
        case "trace": return patch(id, (m) => ({ ...m, traces: [...m.traces, data as TraceInfo] }));
        case "reset": return patch(id, (m) => ({ ...m, text: "" }));
        case "token": return patch(id, (m) => ({ ...m, text: m.text + (data as { text: string }).text }));
        case "preview":
          setActivePreviewId((data as Preview).confirmation_id);
          return patch(id, (m) => ({ ...m, preview: data as Preview }));
        case "cart":
          notifyCartChanged();
          return patch(id, (m) => ({ ...m, cart: data as Cart }));
        case "group": return patch(id, (m) => ({ ...m, group: data as GroupInvite }));
        case "model": return; // received for the logs, never shown to customers
        case "order": {
          const order = data as PlacedOrder;
          setActivePreviewId(null);
          notifyCartChanged();
          knownStatus.current[order.order_id] ??= order.status;
          return patch(id, (m) => ({ ...m, order }));
        }
        case "state": {
          const state = (data as { state: ChatState }).state;
          setChatState(state);
          if (state !== "PREVIEW_SHOWN" && state !== "WARNINGS_PENDING") setActivePreviewId(null);
          return;
        }
        case "suggestions": return patch(id, (m) => ({ ...m, suggestions: (data as { items: string[] }).items }));
        case "error": return setError(REPLY_ERROR);
        case "done": {
          setActive((data as { conversation_id: string }).conversation_id);
        }
      }
    };
    try {
      await streamSSE(
        "/api/chat",
        { method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ ...payload, conversation_id: conversationId.current }) },
        (m) => handle(m.event, m.data),
      );
    } catch {
      setError(NETWORK_ERROR);
    } finally {
      setMessages((ms) => ms.filter((m) => m.id !== id || m.text || m.traces.length || m.preview || m.order));
      setStreaming(false);
      notifyCartChanged();
      refreshConversations();
    }
  }, []);

  const sendInput = () => {
    const text = input.trim();
    if (!text || streaming) return;
    setInput("");
    void send({ message: text }, text);
  };

  const retry = () => {
    const last = lastSend.current;
    if (last && !streaming) void send(last.payload, last.shown, true);
  };
  const summary = cart && cart.item_count > 0 ? `${cart.item_count} ${cart.item_count === 1 ? "item" : "items"} · ${money(cart.total)}` : "Cart is empty";
  const activeTitle = conversations.find((c) => c.id === activeId)?.title ?? "New chat";
  return (
    <div className="mx-auto flex max-w-[96rem] gap-4 p-3 sm:p-4">
      <ConversationSidebar
        items={conversations}
        activeId={activeId}
        busy={streaming}
        open={chatsOpen}
        collapsed={chatsCollapsed}
        onClose={() => setChatsOpen(false)}
        onSelect={(id) => id !== activeId && openConversation(id)}
        onNew={() => void newChat()}
        onRename={renameConversation}
        onDelete={deleteConversation}
      />
      <Card className="flex h-[calc(100dvh-9.5rem)] min-h-[28rem] min-w-0 flex-1 flex-col overflow-hidden lg:h-[calc(100dvh-6.5rem)]">
        <div className="flex items-center gap-2 border-b border-stone-200 px-3 py-2">
          <button type="button" aria-label="Chats" aria-expanded={chatsOpen} onClick={toggleChats} className="inline-flex h-9 items-center gap-2 rounded-lg px-2 text-sm font-medium text-stone-700 hover:bg-stone-100">
            <PanelLeft className="size-4" aria-hidden /><span className="hidden sm:inline">Chats</span>
          </button>
          <p className="min-w-0 flex-1 truncate text-sm font-semibold text-stone-800">{activeTitle}</p>
        </div>
        <MessageList
          messages={messages}
          usual={usual}
          day={day}
          streaming={streaming}
          error={error}
          activePreviewId={activePreviewId}
          busy={streaming}
          secondStep={chatState === "WARNINGS_PENDING"}
          onPick={(text) => void send({ message: text }, text)}
          onRetry={retry}
          onConfirm={(cid) => void send({ action: { type: "confirm", confirmation_id: cid } }, "Confirm")}
          onChange={() => { setChanging(true); inputRef.current?.focus(); }}
          onCancel={(cid) => void send({ action: { type: "decline", confirmation_id: cid } }, "Cancel")}
        />
        <div id="chat-sheet" hidden={!sheetOpen} className="max-h-64 space-y-3 overflow-y-auto border-t border-stone-200 bg-stone-50 p-3 2xl:hidden">
          <CartPanel cart={cart} />
          <OrderTracker orders={Object.values(orders)} />
        </div>
        <div className="space-y-2 border-t border-stone-200 bg-white p-3 sm:p-4">
          <button
            type="button"
            aria-expanded={sheetOpen}
            aria-controls="chat-sheet"
            onClick={() => setSheetOpen(!sheetOpen)}
            className="flex w-full items-center gap-2 rounded-xl bg-stone-100 px-3 py-2 text-sm font-medium text-stone-700 2xl:hidden"
          >
            <ShoppingBag className="size-4" aria-hidden />{summary}
            <ChevronUp aria-hidden className={cn("ml-auto size-4 transition", sheetOpen && "rotate-180")} />
          </button>
          {usual && !streaming && messages.length > 0 && (
            <button type="button" onClick={() => void send({ message: "Order my usual" }, "Order my usual")} className="rounded-full border border-brand-300 bg-brand-50 px-3 py-1 text-sm text-brand-700 hover:bg-brand-100">
              {usual.message.replace(/\?$/, "")}
            </button>
          )}
          {!streaming && (
            <GroupChips hasCart={!!cart && cart.item_count > 0} onPick={(text) => { setInput(text); inputRef.current?.focus(); }} />
          )}
          <Composer
            value={input}
            busy={streaming}
            inputRef={inputRef}
            placeholder={changing ? "What would you like to change?" : DEFAULT_PLACEHOLDER}
            onChange={setInput}
            onSend={sendInput}
          />
        </div>
      </Card>
      <aside aria-label="Cart and orders" className="hidden w-80 shrink-0 space-y-4 2xl:block">
        <CartPanel cart={cart} />
        <OrderTracker orders={Object.values(orders)} />
      </aside>
    </div>
  );
}
