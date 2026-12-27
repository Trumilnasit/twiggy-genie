import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { AlertCircle, SearchX } from "lucide-react";
import { api } from "../api/client";
import type { BrowseResult } from "../api/extra";
import FilterBar from "../components/browse/FilterBar";
import { EMPTY_FILTERS, fromParams, toQuery, type Filters } from "../components/browse/filters";
import MiniCartBar from "../components/browse/MiniCartBar";
import RestaurantCard from "../components/browse/RestaurantCard";
import SafetyBanner from "../components/browse/SafetyBanner";
import { useAddToCart } from "../components/browse/useAddToCart";
import { Button, EmptyState, Skeleton } from "../ui";

const DEBOUNCE_MS = 300;

function CardSkeletons() {
  return (
    <div aria-busy="true" aria-label="Loading restaurants" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
      {[0, 1, 2, 3, 4, 5].map((i) => (
        <div key={i} className="overflow-hidden rounded-card border border-stone-200 bg-white">
          <Skeleton className="h-28 rounded-none" />
          <div className="space-y-3 p-4"><Skeleton className="h-5 w-2/3" /><Skeleton className="h-4 w-1/2" /><Skeleton className="h-9 w-full" /><Skeleton className="h-9 w-full" /></div>
        </div>
      ))}
    </div>
  );
}

export default function Browse() {
  const [params, setParams] = useSearchParams();
  const filters = useMemo(() => fromParams(params), [params]);
  const query = toQuery(filters);
  const [result, setResult] = useState<BrowseResult | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const { add, setQty, qtyOf, ui } = useAddToCart();

  const change = (patch: Partial<Filters>) => setParams(toQuery({ ...filters, ...patch }), { replace: true });
  const clear = () => setParams("", { replace: true });

  useEffect(() => {
    let current = true;
    setError("");
    const timer = setTimeout(() => {
      api.get<BrowseResult>(`/api/restaurants?${query}`)
        .then((r) => current && setResult(r))
        .catch((e: Error) => current && (setError(e.message || "Could not load restaurants."), setResult(null)));
    }, DEBOUNCE_MS);
    return () => { current = false; clearTimeout(timer); };
  }, [query, attempt]);

  const loading = !result && !error;
  const filtered = query !== toQuery(EMPTY_FILTERS);
  return (
    <div className="mx-auto max-w-6xl space-y-4 px-4 pb-32 pt-4">
      <FilterBar filters={filters} onChange={change} onClear={clear} />
      {result && <SafetyBanner profile={result.profile_applied} hidden={result.hidden_unsafe_count} />}
      {error && (
        <EmptyState icon={AlertCircle} title="We couldn't load restaurants" description={error}
          action={<Button onClick={() => setAttempt((n) => n + 1)}>Retry</Button>} />
      )}
      {loading && <CardSkeletons />}
      {result && result.restaurants.length === 0 && (
        <EmptyState icon={SearchX} title="No restaurants match these filters"
          description="Try a different dish, a wider price or delivery time, or include closed restaurants."
          action={filtered ? <Button onClick={clear}>Clear filters</Button> : undefined} />
      )}
      {result && result.restaurants.length > 0 && (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {result.restaurants.map((r) => <RestaurantCard key={r.id} restaurant={r} qtyOf={qtyOf} onAdd={add} onSetQty={setQty} />)}
        </div>
      )}
      {ui}
      <MiniCartBar />
    </div>
  );
}
