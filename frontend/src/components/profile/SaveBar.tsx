import { Button } from "../../ui";
/** Only mounted while there are unsaved changes. Sticks above the mobile tab bar. */
export function SaveBar({ saving, onSave, onDiscard }: { saving: boolean; onSave: () => void; onDiscard: () => void }) {
  return (
    <div role="region" aria-label="Unsaved changes" className="sticky bottom-20 z-20 flex animate-rise items-center justify-between gap-3 rounded-card border border-stone-200 bg-white p-3 shadow-soft lg:bottom-4">
      <p className="px-2 text-sm font-medium text-stone-700">You have unsaved changes</p>
      <div className="flex gap-2">
        <Button variant="ghost" size="sm" onClick={onDiscard} disabled={saving}>Discard</Button>
        <Button size="sm" onClick={onSave} loading={saving}>Save changes</Button>
      </div>
    </div>
  );
}
