import { MapPin } from "lucide-react";
import type { User } from "../../api/client";
import { DIET_LABELS } from "../../api/extra";
import { Avatar, Badge, Card, VegMark, dietMark } from "../../ui";
export function ProfileHeader({ user }: { user: User }) {
  const display = user.name || user.email;
  return (
    <Card className="flex items-center gap-4 p-5">
      <Avatar name={display} size="lg" />
      <div className="min-w-0">
        <h2 className="truncate text-lg font-semibold text-stone-900">{display}</h2>
        <p className="truncate text-sm text-stone-500">{user.email}</p>
        <div className="mt-2 flex flex-wrap gap-2">
          <Badge><VegMark type={dietMark(user.diet)} className="size-3.5" />{DIET_LABELS[user.diet]}</Badge>
          <Badge><MapPin className="size-3" aria-hidden />{user.neighbourhood}, {user.city}</Badge>
        </div>
      </div>
    </Card>
  );
}
