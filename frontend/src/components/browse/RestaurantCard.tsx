import { Link } from "react-router-dom";
import { Bike, Clock, MapPin, Star } from "lucide-react";
import type { Restaurant } from "../../api/client";
import { Badge, VegMark, cn } from "../../ui";
import AddControl from "./AddControl";
import { fastestEta, knownFor, priceBand, themeFor } from "./cuisine";

interface Props {
  restaurant: Restaurant;
  qtyOf: (dishId: string) => number;
  onAdd: (dishId: string, name: string) => void;
  onSetQty: (dishId: string, quantity: number) => void;
}

export function RatingPill({ rating }: { rating: number }) {
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-green-600 px-2 py-0.5 text-xs font-semibold text-white">
      <Star className="size-3 fill-white" aria-hidden />{rating}
    </span>
  );
}

export function PriceBand({ band }: { band: number }) {
  return (
    <span aria-label={`Price level ${band} of 4`} className="text-xs font-medium">
      <span className="text-stone-800">{"₹".repeat(band)}</span><span className="text-stone-300">{"₹".repeat(4 - band)}</span>
    </span>
  );
}

/** Restaurant names do not describe the food, so the cuisine is shown prominently next to them. */
export function CuisineBadge({ cuisine, className }: { cuisine: string; className?: string }) {
  const { icon: Icon } = themeFor(cuisine);
  return (
    <span className={cn("inline-flex items-center gap-1 rounded-full bg-stone-900 px-2.5 py-0.5 text-xs font-semibold text-white", className)}>
      <Icon className="size-3" aria-hidden />{cuisine}
    </span>
  );
}
export function CoverTile({ cuisine, className }: { cuisine: string; className?: string }) {
  const { icon: Icon, cover } = themeFor(cuisine);
  return (
    <div aria-hidden className={cn("relative overflow-hidden bg-gradient-to-br", cover, className)}>
      <Icon className="absolute -bottom-3 -right-3 size-24 rotate-12 text-white/25" />
      <span className="absolute bottom-3 left-4 grid size-11 place-items-center rounded-full bg-white/90 text-stone-800 shadow-sm">
        <Icon className="size-5" />
      </span>
    </div>
  );
}

export default function RestaurantCard({ restaurant: r, qtyOf, onAdd, onSetQty }: Props) {
  const eta = fastestEta(r.dishes);
  return (
    <article className={cn("group relative flex flex-col overflow-hidden rounded-card border border-stone-200 bg-white shadow-soft transition hover:shadow-md focus-within:ring-2 focus-within:ring-brand-500", !r.is_open && "opacity-80")}>
      <div className="relative">
        <CoverTile cuisine={r.cuisine} className="h-28" />
        <Badge tone={r.is_open ? "success" : "danger"} className="absolute right-3 top-3 shadow-sm">{r.is_open ? "Open" : "Closed"}</Badge>
      </div>
      <div className="space-y-2 p-4 pb-2">
        <div className="flex items-start justify-between gap-2">
          <h3 className="text-base font-semibold leading-snug text-stone-900">
            <Link to={`/restaurants/${r.id}`} className="outline-none after:absolute after:inset-0 after:content-[''] focus-visible:underline">{r.name}</Link>
          </h3>
          <RatingPill rating={r.rating} />
        </div>
        <p className="flex items-center gap-2 text-sm text-stone-500"><CuisineBadge cuisine={r.cuisine} /> <PriceBand band={priceBand(r.dishes)} /></p>
        {knownFor(r.description) && <p className="text-sm text-stone-600">{knownFor(r.description)}</p>}
        <div className="flex flex-wrap gap-2 text-xs text-stone-600">
          <span className="inline-flex items-center gap-1 rounded-full bg-stone-100 px-2.5 py-1"><MapPin className="size-3.5" aria-hidden />{r.distance_km} km</span>
          {eta !== null && <span className="inline-flex items-center gap-1 rounded-full bg-stone-100 px-2.5 py-1"><Clock className="size-3.5" aria-hidden />{eta} min</span>}
          {!r.is_open && <span className="inline-flex items-center gap-1 rounded-full bg-stone-100 px-2.5 py-1"><Bike className="size-3.5" aria-hidden />Not delivering now</span>}
        </div>
      </div>
      <ul aria-label={`Recommended at ${r.name}`} className="relative z-10 mt-auto divide-y divide-stone-100 px-4 pb-3">
        {r.dishes.slice(0, 3).map((d) => (
          <li key={d.id} className="flex items-center gap-3 py-2">
            <VegMark type={d.veg_type} />
            <span className="min-w-0 flex-1 truncate text-sm text-stone-800">{d.name}</span>
            <span className="text-sm font-medium text-stone-700">₹{d.price}</span>
            <AddControl compact name={d.name} quantity={qtyOf(d.id)} disabled={!r.is_open} onAdd={() => onAdd(d.id, d.name)} onSetQty={(q) => onSetQty(d.id, q)} />
          </li>
        ))}
      </ul>
    </article>
  );
}
