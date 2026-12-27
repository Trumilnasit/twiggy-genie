const WITH_CART = ["Share my cart with friends", "Start a group order", "Dosto ke saath order karna hai"];
const WITHOUT_CART = ["Order with friends from a restaurant"];
interface Props {
  hasCart: boolean;
  onPick: (text: string) => void;
}
/** Phrases that start a group order. Clicking fills the message box (it does not send), so the user can edit first. */
export default function GroupChips({ hasCart, onPick }: Props) {
  return (
    <div className="-mx-1 flex gap-2 overflow-x-auto px-1 pb-0.5" role="group" aria-label="Group order shortcuts">
      {(hasCart ? WITH_CART : WITHOUT_CART).map((text) => (
        <button key={text} type="button" onClick={() => onPick(text)} className="shrink-0 rounded-full border border-stone-200 bg-white px-3 py-1 text-xs text-stone-600 transition hover:border-brand-300 hover:text-brand-700">
          {text}
        </button>
      ))}
    </div>
  );
}
