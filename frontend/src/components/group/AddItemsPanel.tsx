import { useEffect, useState } from "react";
import type { Menu } from "../../api/extra";
import { friendlyError } from "../../api/errors";
import { Button, Card, Skeleton } from "../../ui";
import DishRow from "../browse/DishRow";
import SafetyBanner from "../browse/SafetyBanner";
import { menuSections } from "../browse/sections";
import { groupApi, type Group } from "./api";

interface Props {
  group: Group;
  onChange: (group: Group) => void;
  onError: (message: string) => void;
}

/** The restaurant menu, marked safe or unsafe for the person signed in (not for the host). */
export default function AddItemsPanel({ group, onChange, onError }: Props) {
  const [menu, setMenu] = useState<Menu | null>(null);
  const [failed, setFailed] = useState("");
  const [attempt, setAttempt] = useState(0);
  const mine = group.members.find((m) => m.is_you)?.items ?? [];
  const qtyOf = (dishId: string) => mine.find((i) => i.dish_id === dishId)?.quantity ?? 0;

  useEffect(() => {
    let current = true;
    setFailed("");
    groupApi.menu(group.id)
      .then((m) => current && setMenu(m))
      .catch((e) => current && setFailed(friendlyError(e, "We couldn't load the menu.")));
    return () => { current = false; };
  }, [group.id, attempt]);

  async function save(dishId: string, quantity: number, mode: "add" | "set_quantity") {
    try {
      onChange(await groupApi.setItem(group.id, dishId, quantity, mode));
    } catch (e) {
      onError(friendlyError(e, "We couldn't update your items."));
    }
  }

  if (failed) {
    return <Card className="space-y-3 p-5 text-center"><p className="text-sm text-stone-700">{failed}</p><Button variant="secondary" onClick={() => setAttempt((n) => n + 1)}>Retry</Button></Card>;
  }
  if (!menu) return <div aria-busy="true" aria-label="Loading menu" className="space-y-3"><Skeleton className="h-16" /><Skeleton className="h-16" /></div>;
  const orderable = menu.restaurant.is_open && menu.restaurant.deliverable;

  return (
    <div className="space-y-4">
      <h2 className="text-lg font-semibold text-stone-900">Add your food</h2>
      <SafetyBanner profile={menu.profile_applied} hidden={0} />
      {menuSections(menu.dishes).map((s) => (
        <section key={s.id} aria-labelledby={`group-${s.id}`} className="rounded-card border border-stone-200 bg-white px-4 shadow-soft">
          <h3 id={`group-${s.id}`} className="pt-4 text-base font-semibold text-stone-900">{s.title}</h3>
          <ul className="divide-y divide-stone-100">
            {s.dishes.map((d) => (
              <DishRow key={d.id} dish={d} quantity={qtyOf(d.id)} disabled={!orderable}
                onAdd={() => save(d.id, 1, "add")} onSetQty={(q) => save(d.id, q, "set_quantity")} />
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}
