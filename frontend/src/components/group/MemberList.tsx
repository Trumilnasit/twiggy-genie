import { Trash2, UserMinus } from "lucide-react";
import { Avatar, Badge, Card, VegMark } from "../../ui";
import type { Group } from "./api";

interface Props {
  group: Group;
  editable: boolean;
  onRemoveItem: (memberId: string, dishId: string, name: string) => void;
  onRemoveMember: (memberId: string, name: string) => void;
}

/** Everyone in the group with what they picked. You can remove your own dishes; the host can remove any. */
export default function MemberList({ group, editable, onRemoveItem, onRemoveMember }: Props) {
  return (
    <Card className="divide-y divide-stone-100">
      <h2 className="px-4 pt-4 pb-3 text-base font-semibold text-stone-900 sm:px-5">Who's in ({group.members.length})</h2>
      {group.members.map((m) => {
        const canEdit = editable && (m.is_you || group.is_host);
        return (
          <section key={m.member_id} aria-label={m.is_you ? "Your items" : `${m.name}'s items`} className="space-y-2 px-4 py-3 sm:px-5">
            <div className="flex items-center gap-3">
              <Avatar name={m.name} size="sm" />
              <p className="min-w-0 flex-1 truncate font-medium text-stone-900">
                {m.is_you ? `${m.name} (you)` : m.name}
              </p>
              {m.is_host && <Badge tone="brand">Host</Badge>}
              <span className="text-sm font-semibold tabular-nums">₹{m.subtotal}</span>
              {editable && group.is_host && !m.is_host && (
                <button type="button" onClick={() => onRemoveMember(m.member_id, m.name)} aria-label={`Remove ${m.name} from the group`}
                  className="grid size-8 place-items-center rounded-lg text-stone-500 hover:bg-stone-100"><UserMinus className="size-4" aria-hidden /></button>
              )}
            </div>
            {m.items.length === 0 ? (
              <p className="pl-11 text-sm text-stone-500">{m.is_you ? "Add something from the menu below." : "Still choosing…"}</p>
            ) : (
              <ul className="space-y-1 pl-11">
                {m.items.map((i) => (
                  <li key={i.dish_id} className="flex items-center gap-2 text-sm text-stone-700">
                    {i.veg_type && <VegMark type={i.veg_type} />}
                    <span className="min-w-0 flex-1">{i.quantity} × {i.name}</span>
                    <span className="tabular-nums">₹{i.line_total}</span>
                    {canEdit && (
                      <button type="button" onClick={() => onRemoveItem(m.member_id, i.dish_id, i.name)} aria-label={`Remove ${i.name}${m.is_you ? "" : ` for ${m.name}`}`}
                        className="grid size-7 place-items-center rounded-lg text-red-600 hover:bg-red-50"><Trash2 className="size-4" aria-hidden /></button>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </section>
        );
      })}
      <div className="flex justify-between px-4 py-3 text-base font-semibold sm:px-5"><span>Group total</span><span className="tabular-nums">₹{group.total}</span></div>
    </Card>
  );
}
