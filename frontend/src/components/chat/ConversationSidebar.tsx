import { useEffect, useRef, useState } from "react";
import { MoreHorizontal, Pencil, Plus, Trash2, X } from "lucide-react";
import type { ConversationSummary } from "../../api/chatTypes";
import { Button, Modal, cn } from "../../ui";
import { groupConversations, relativeTime } from "./conversations";

interface Props {
  items: ConversationSummary[];
  activeId: string | null;
  busy: boolean;
  open: boolean; // slide-over state on small screens
  collapsed: boolean; // hidden column on wide screens
  onClose: () => void;
  onSelect: (id: string) => void;
  onNew: () => void;
  onRename: (id: string, title: string) => void;
  onDelete: (id: string) => void;
}

function Item({ item, active, busy, onSelect, onRename, onDelete }: {
  item: ConversationSummary; active: boolean; busy: boolean;
  onSelect: () => void; onRename: (title: string) => void; onDelete: () => void;
}) {
  const [menu, setMenu] = useState(false);
  const [renaming, setRenaming] = useState(false);
  const [draft, setDraft] = useState(item.title);
  const ref = useRef<HTMLLIElement>(null);
  useEffect(() => {
    if (!menu) return;
    const away = (e: MouseEvent) => !ref.current?.contains(e.target as Node) && setMenu(false);
    document.addEventListener("mousedown", away);
    return () => document.removeEventListener("mousedown", away);
  }, [menu]);
  const save = () => {
    const title = draft.trim();
    setRenaming(false);
    if (title && title !== item.title) onRename(title);
  };
  return (
    <li ref={ref} className="relative">
      {renaming ? (
        <input
          autoFocus aria-label="Chat name" value={draft} maxLength={80}
          onChange={(e) => setDraft(e.target.value)} onBlur={save}
          onKeyDown={(e) => { if (e.key === "Enter") save(); if (e.key === "Escape") setRenaming(false); }}
          className="w-full rounded-lg border border-brand-500 px-3 py-2 text-sm focus:outline-none focus:ring-4 focus:ring-brand-100"
        />
      ) : (
        <>
          <button
            type="button" disabled={busy} onClick={onSelect} aria-current={active ? "true" : undefined}
            className={cn("block w-full rounded-lg px-3 py-2 pr-9 text-left transition disabled:opacity-60", active ? "bg-brand-50 text-brand-800" : "hover:bg-stone-100")}
          >
            <span className="block truncate text-sm font-medium">{item.title}</span>
            <span className="block truncate text-xs text-stone-500">{relativeTime(item.updated_at)}</span>
          </button>
          <button
            type="button" aria-label={`Options for ${item.title}`} aria-haspopup="menu" aria-expanded={menu}
            onClick={() => setMenu(!menu)}
            className="absolute right-1.5 top-2 grid size-7 place-items-center rounded-md text-stone-500 hover:bg-stone-200"
          ><MoreHorizontal className="size-4" aria-hidden /></button>
          {menu && (
            <div role="menu" className="absolute right-1 top-9 z-10 w-36 rounded-card border border-stone-200 bg-white p-1 shadow-soft">
              <button role="menuitem" onClick={() => { setMenu(false); setDraft(item.title); setRenaming(true); }} className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm hover:bg-stone-100"><Pencil className="size-4" aria-hidden />Rename</button>
              <button role="menuitem" onClick={() => { setMenu(false); onDelete(); }} className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm text-red-700 hover:bg-red-50"><Trash2 className="size-4" aria-hidden />Delete</button>
            </div>
          )}
        </>
      )}
    </li>
  );
}

/** Chat history. A fixed slide-over below the xl breakpoint, a plain column from xl up. */
export default function ConversationSidebar({ items, activeId, busy, open, collapsed, onClose, onSelect, onNew, onRename, onDelete }: Props) {
  const [toDelete, setToDelete] = useState<ConversationSummary | null>(null);
  const groups = groupConversations(items);
  return (
    <>
      {open && <div className="fixed inset-0 z-30 bg-stone-900/40 xl:hidden" onClick={onClose} aria-hidden />}
      <aside
        aria-label="Chats"
        className={cn(
          "fixed inset-y-0 left-0 z-40 flex w-[85vw] max-w-xs flex-col gap-3 bg-white p-3 shadow-xl transition-transform",
          "xl:static xl:z-auto xl:w-64 xl:max-w-none xl:shrink-0 xl:translate-x-0 xl:rounded-card xl:border xl:border-stone-200 xl:shadow-none",
          open ? "translate-x-0" : "-translate-x-full",
          collapsed && "xl:hidden",
        )}
      >
        <div className="flex items-center gap-2">
          <Button onClick={onNew} disabled={busy} className="flex-1"><Plus className="size-4" aria-hidden />New chat</Button>
          <button type="button" aria-label="Close chats" onClick={onClose} className="grid size-9 place-items-center rounded-lg text-stone-500 hover:bg-stone-100 xl:hidden"><X className="size-4" aria-hidden /></button>
        </div>
        <nav aria-label="Chat history" className="min-h-0 flex-1 space-y-4 overflow-y-auto">
          {groups.length === 0 && <p className="px-2 py-4 text-sm text-stone-500">Your chats will show up here.</p>}
          {groups.map((g) => (
            <section key={g.label} aria-label={g.label}>
              <h3 className="px-3 pb-1 text-xs font-semibold uppercase tracking-wide text-stone-500">{g.label}</h3>
              <ul className="space-y-0.5">
                {g.items.map((c) => (
                  <Item
                    key={c.id} item={c} active={c.id === activeId} busy={busy}
                    onSelect={() => onSelect(c.id)} onRename={(t) => onRename(c.id, t)} onDelete={() => setToDelete(c)}
                  />
                ))}
              </ul>
            </section>
          ))}
        </nav>
      </aside>
      <Modal open={toDelete !== null} onClose={() => setToDelete(null)} title="Delete this chat?">
        <p className="text-sm text-stone-600">“{toDelete?.title}” and its messages will be removed. Your cart and orders are not affected.</p>
        <div className="mt-5 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
          <Button variant="secondary" onClick={() => setToDelete(null)}>Keep chat</Button>
          <Button variant="danger" onClick={() => { const id = toDelete!.id; setToDelete(null); onDelete(id); }}>Delete chat</Button>
        </div>
      </Modal>
    </>
  );
}
