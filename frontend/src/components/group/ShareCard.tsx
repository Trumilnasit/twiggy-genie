import { Copy, Share2, ShieldCheck } from "lucide-react";
import { Button, Card, useToast } from "../../ui";

/** Invite link with Copy and, where the device supports it, the native share sheet. */
export default function ShareCard({ shareUrl, restaurantName }: { shareUrl: string; restaurantName: string }) {
  const toast = useToast();
  const link = `${window.location.origin}${shareUrl}`;
  const canShare = typeof navigator.share === "function";

  async function copy() {
    try {
      await navigator.clipboard.writeText(link);
      toast("Link copied. Send it to your friends.", "success");
    } catch {
      toast("Couldn't copy automatically. Select the link and copy it.", "error");
    }
  }

  async function share() {
    try {
      await navigator.share({ title: "Join my group order", text: `Add your food to our order from ${restaurantName}`, url: link });
    } catch {
      // closing the share sheet is not an error
    }
  }

  return (
    <Card className="space-y-3 p-4 sm:p-5">
      <h2 className="text-base font-semibold text-stone-900">Invite friends</h2>
      <div className="flex flex-col gap-2 sm:flex-row">
        <input readOnly value={link} aria-label="Invite link" onFocus={(e) => e.currentTarget.select()}
          className="h-11 min-w-0 flex-1 rounded-control border border-stone-300 bg-stone-50 px-3 text-sm text-stone-700" />
        <div className="flex gap-2">
          <Button variant="secondary" onClick={copy}><Copy className="size-4" aria-hidden />Copy link</Button>
          {canShare && <Button onClick={share}><Share2 className="size-4" aria-hidden />Share</Button>}
        </div>
      </div>
      <p className="flex items-start gap-2 text-sm text-stone-600">
        <ShieldCheck className="mt-0.5 size-4 shrink-0 text-green-600" aria-hidden />
        Friends sign in and add their own food. Everyone's allergies are respected.
      </p>
    </Card>
  );
}
