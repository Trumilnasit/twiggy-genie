import { useNavigate } from "react-router-dom";
import { Button, Modal } from "../../ui";
import { restaurantName } from "./model";
import type { ReorderDialog as DialogState } from "./useReorder";
interface Props {
  dialog: DialogState | null;
  onClose: () => void;
  onReplace: () => void;
}
/** Two states: "Replace your cart?" when another restaurant is in the cart, and the result of a reorder. */
export function ReorderDialog({ dialog, onClose, onReplace }: Props) {
  const navigate = useNavigate();
  if (!dialog) return null;
  if (dialog.kind === "conflict") {
    return (
      <Modal open onClose={onClose} title="Replace your cart?">
        <p className="text-sm text-stone-600">
          Your cart has {dialog.itemCount} {dialog.itemCount === 1 ? "item" : "items"} from {dialog.current}. A cart can hold dishes from one restaurant, so ordering again from {restaurantName(dialog.order)} will clear it.
        </p>
        <div className="mt-5 flex justify-end gap-2">
          <Button variant="ghost" onClick={onClose}>Keep my cart</Button>
          <Button onClick={() => { onClose(); onReplace(); }}>Replace cart</Button>
        </div>
      </Modal>
    );
  }
  const { added, failed, restaurant } = dialog;
  return (
    <Modal open onClose={onClose} title={added > 0 ? "Added to your cart" : "Couldn't reorder"}>
      <div className="space-y-3 text-sm text-stone-600">
        {added > 0 && <p>{added} {added === 1 ? "dish" : "dishes"} from {restaurant} {added === 1 ? "is" : "are"} in your cart.</p>}
        {failed.length > 0 && (
          <div role="alert" className="rounded-control bg-amber-50 p-3 text-amber-900">
            <p className="font-medium">{failed.length === 1 ? "One item" : `${failed.length} items`} could not be added:</p>
            <ul className="mt-1 list-disc pl-5">
              {failed.map((f) => <li key={f.name}>{f.name}: {f.reason}</li>)}
            </ul>
          </div>
        )}
      </div>
      <div className="mt-5 flex justify-end gap-2">
        <Button variant="ghost" onClick={onClose}>{added > 0 ? "Keep browsing" : "Close"}</Button>
        {added > 0 && <Button onClick={() => { onClose(); navigate("/cart"); }}>View cart</Button>}
      </div>
    </Modal>
  );
}
