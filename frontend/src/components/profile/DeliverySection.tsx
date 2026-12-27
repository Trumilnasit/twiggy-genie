import { useEffect, useState } from "react";
import { Building2, MapPin } from "lucide-react";
import { api } from "../../api/client";
import type { Neighbourhood } from "../../api/extra";
import { CITIES } from "../../onboarding/model";
import { Chip, SelectCard, Textarea } from "../../ui";
import { FieldError, Section } from "./Section";
import type { SectionProps } from "./model";
export function DeliverySection({ draft, update, errors }: SectionProps) {
  const [loaded, setLoaded] = useState<{ city: string; list: Neighbourhood[] } | null>(null);
  const city = draft.city;
  useEffect(() => {
    if (!city) return;
    api.get<{ neighbourhoods: Neighbourhood[] }>(`/api/neighbourhoods?city=${encodeURIComponent(city)}`)
      .then((r) => setLoaded({ city, list: r.neighbourhoods }))
      .catch(() => setLoaded({ city, list: [] }));
  }, [city]);
  const options = loaded?.city === city ? loaded.list : [];
  const loading = loaded?.city !== city;
  // After a city change, start from the city's central neighbourhood so the address is never half-set.
  useEffect(() => {
    if (!draft.neighbourhood && options.length > 0) update({ neighbourhood: (options.find((n) => n.is_central) ?? options[0]).name });
  }, [draft.neighbourhood, options, update]);
  return (
    <Section icon={MapPin} title="Delivery" description="Where Genie sends your orders. Only this address is ever used.">
      <div className="space-y-5">
        <fieldset>
          <legend className="mb-2 text-sm font-medium text-stone-700">City</legend>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            {CITIES.map((c) => (
              <SelectCard key={c} selected={draft.city === c} icon={Building2} title={c} onClick={() => update({ city: c, neighbourhood: null })} />
            ))}
          </div>
          <FieldError message={errors.city} />
        </fieldset>
        <fieldset>
          <legend className="mb-2 text-sm font-medium text-stone-700">Neighbourhood</legend>
          {loading ? <p className="text-sm text-stone-500">Loading neighbourhoods…</p> : (
            <div className="flex flex-wrap gap-2">
              {options.map((n) => <Chip key={n.name} selected={draft.neighbourhood === n.name} onClick={() => update({ neighbourhood: n.name })}>{n.name}</Chip>)}
            </div>
          )}
          <FieldError message={errors.neighbourhood} />
        </fieldset>
        <Textarea label="Address" placeholder="Flat / house no., street, landmark" value={draft.addressLine} error={errors.address_line} onChange={(e) => update({ addressLine: e.target.value })} />
      </div>
    </Section>
  );
}
