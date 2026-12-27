import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { AlertCircle, ChevronLeft, Clock, MapPin } from "lucide-react";
import { api } from "../api/client";
import type { Menu } from "../api/extra";
import { cn, Badge, Button, EmptyState, Skeleton } from "../ui";
import { fastestEta, knownFor, priceBand } from "../components/browse/cuisine";
import DishRow from "../components/browse/DishRow";
import MiniCartBar from "../components/browse/MiniCartBar";
import { CoverTile, CuisineBadge, PriceBand, RatingPill } from "../components/browse/RestaurantCard";
import SafetyBanner from "../components/browse/SafetyBanner";
import { menuSections } from "../components/browse/sections";
import { useAddToCart } from "../components/browse/useAddToCart";
import StartGroupButton from "../components/group/StartGroupButton";

function MenuSkeleton() {
  return (
    <div aria-busy="true" aria-label="Loading menu" className="space-y-4">
      <Skeleton className="h-40 w-full rounded-card" />
      {[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-20 w-full" />)}
    </div>
  );
}

export default function Restaurant() {
  const { id } = useParams();
  const [menu, setMenu] = useState<Menu | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [activeTab, setActiveTab] = useState("");
  const { add, setQty, qtyOf, ui } = useAddToCart();

  useEffect(() => {
    let current = true;
    setError("");
    setMenu(null);
    api.get<Menu>(`/api/restaurants/${id}/menu`)
      .then((m) => current && setMenu(m))
      .catch((e: Error) => current && setError(e.message || "Could not load this menu."));
    return () => { current = false; };
  }, [id, attempt]);

  const jumpTo = (sectionId: string) => {
    setActiveTab(sectionId);
    document.getElementById(`section-${sectionId}`)?.scrollIntoView?.({ behavior: "smooth", block: "start" });
  };

  const back = <Link to="/browse" className="inline-flex items-center gap-1 text-sm font-medium text-brand-700 hover:underline"><ChevronLeft className="size-4" aria-hidden />Back to browse</Link>;
  if (error) {
    return (
      <div className="mx-auto max-w-3xl space-y-4 p-4">
        {back}
        <EmptyState icon={AlertCircle} title="We couldn't load this menu" description={error} action={<Button onClick={() => setAttempt((n) => n + 1)}>Retry</Button>} />
      </div>
    );
  }
  if (!menu) return <div className="mx-auto max-w-3xl space-y-4 p-4">{back}<MenuSkeleton /></div>;

  const r = menu.restaurant;
  const orderable = r.is_open && r.deliverable;
  const sections = menuSections(menu.dishes);
  const eta = fastestEta(menu.dishes);
  return (
    <div className="mx-auto max-w-3xl space-y-4 px-4 pb-32 pt-4">
      {back}
      <header className="overflow-hidden rounded-card border border-stone-200 bg-white shadow-soft">
        <CoverTile cuisine={r.cuisine} className="h-32" />
        <div className="space-y-2 p-4">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-bold text-stone-900">{r.name}</h1>
            <Badge tone={r.is_open ? "success" : "danger"}>{r.is_open ? "Open" : "Closed"}</Badge>
            {orderable && <StartGroupButton restaurantId={r.id} className="ml-auto" />}
          </div>
          <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-stone-600">
            <CuisineBadge cuisine={r.cuisine} /><RatingPill rating={r.rating} /><PriceBand band={priceBand(menu.dishes)} />
            <span className="inline-flex items-center gap-1"><MapPin className="size-4" aria-hidden />{r.distance_km} km</span>
            {eta !== null && <span className="inline-flex items-center gap-1"><Clock className="size-4" aria-hidden />{eta} min</span>}
          </p>
          <p className="text-sm text-stone-600">{knownFor(r.description) || r.description}</p>
          {!r.is_open && <p role="status" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-800">This restaurant is closed right now, so dishes can't be added.</p>}
          {r.is_open && !r.deliverable && <p role="status" className="rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-900">Outside your delivery radius, so dishes can't be added.</p>}
        </div>
      </header>
      <SafetyBanner profile={menu.profile_applied} hidden={0} />
      <nav aria-label="Menu sections" className="sticky top-16 z-20 -mx-4 flex gap-2 overflow-x-auto border-b border-stone-200 bg-stone-50 px-4 py-2 shadow-sm">
        {sections.map((s) => (
          <button key={s.id} type="button" aria-current={activeTab === s.id ? "true" : undefined} onClick={() => jumpTo(s.id)}
            className={cn("shrink-0 rounded-full px-4 py-1.5 text-sm font-medium transition", activeTab === s.id ? "bg-stone-900 text-white" : "bg-white text-stone-700 ring-1 ring-stone-200 hover:ring-stone-300")}>
            {s.title}
          </button>
        ))}
      </nav>
      {sections.map((s) => (
        <section key={s.id} id={`section-${s.id}`} aria-labelledby={`title-${s.id}`} className="scroll-mt-36 rounded-card border border-stone-200 bg-white px-4 shadow-soft">
          <h2 id={`title-${s.id}`} className="pt-4 text-lg font-semibold text-stone-900">{s.title}</h2>
          <ul className="divide-y divide-stone-100">
            {s.dishes.map((d) => (
              <DishRow key={d.id} dish={d} quantity={qtyOf(d.id)} disabled={!orderable} onAdd={() => add(d.id, d.name)} onSetQty={(q) => setQty(d.id, q)} />
            ))}
          </ul>
        </section>
      ))}
      {ui}
      <MiniCartBar />
    </div>
  );
}
