import type { ConversationSummary } from "../../api/chatTypes";

export const GROUPS = ["Today", "Yesterday", "Previous 7 days", "Older"] as const;
export type GroupLabel = (typeof GROUPS)[number];

const startOfDay = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
const DAY_MS = 86_400_000;

function groupOf(updatedAt: string | null, now: Date): GroupLabel {
  if (!updatedAt) return "Older";
  const days = Math.round((startOfDay(now) - startOfDay(new Date(updatedAt))) / DAY_MS);
  return days <= 0 ? "Today" : days === 1 ? "Yesterday" : days <= 7 ? "Previous 7 days" : "Older";
}

/** Conversations (already newest first) split into the sidebar sections; empty sections are left out. */
export function groupConversations(items: ConversationSummary[], now = new Date()) {
  return GROUPS
    .map((label) => ({ label, items: items.filter((c) => groupOf(c.updated_at, now) === label) }))
    .filter((g) => g.items.length > 0);
}

export function relativeTime(updatedAt: string | null, now = new Date()): string {
  if (!updatedAt) return "";
  const then = new Date(updatedAt);
  const minutes = Math.floor((now.getTime() - then.getTime()) / 60_000);
  if (minutes < 1) return "Just now";
  if (minutes < 60) return `${minutes} min ago`;
  const group = groupOf(updatedAt, now);
  if (group === "Today") return `${Math.floor(minutes / 60)} h ago`;
  if (group === "Yesterday") return "Yesterday";
  return then.toLocaleDateString("en-IN", { day: "numeric", month: "short" });
}
