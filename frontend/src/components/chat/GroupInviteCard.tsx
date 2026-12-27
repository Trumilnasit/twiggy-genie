import { Link } from "react-router-dom";
import { Users } from "lucide-react";
import type { GroupInvite } from "../../api/chatTypes";
import ShareCard from "../group/ShareCard";
import { timeLeft } from "../group/api";
/** Invite link of a group order started in the chat: copy, native share, and a button to open the group. */
export default function GroupInviteCard({ group }: { group: GroupInvite }) {
  return (
    <div className="animate-rise space-y-2">
      <ShareCard shareUrl={group.share_path} restaurantName={group.restaurant} />
      <div className="flex items-center justify-between gap-2 text-xs text-stone-500">
        <span>Open for {timeLeft(group.expires_at)}</span>
        <Link to={`/group/${group.group_id}`} className="inline-flex h-10 items-center gap-2 rounded-control bg-gradient-to-r from-brand-600 to-accent-500 px-4 text-sm font-medium text-white hover:brightness-110">
          <Users className="size-4" aria-hidden />Open group order
        </Link>
      </div>
    </div>
  );
}
