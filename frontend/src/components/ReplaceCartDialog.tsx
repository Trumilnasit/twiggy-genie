import type { ConflictDetails } from "../api/extra";
import { Button, Modal } from "../ui";

interface Props {
  conflict: ConflictDetails;
  onYes: () => void;
  onNo: () => void;
}

export default function ReplaceCartDialog({ conflict, onYes, onNo }: Props) {
  const { current_restaurant, new_restaurant, item_count } = conflict;
  return (
    <Modal open onClose={onNo} title="Start a new cart?">
      <p className="text-sm text-stone-600">
        Your cart has {item_count} {item_count === 1 ? "item" : "items"} from {current_restaurant.name}. Adding from{" "}
        {new_restaurant.name} will replace {item_count === 1 ? "it" : "them"}.
      </p>
      <div className="mt-5 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
        <Button variant="secondary" onClick={onNo}>Keep my cart</Button>
        <Button onClick={onYes}>Replace cart</Button>
      </div>
    </Modal>
  );
}
