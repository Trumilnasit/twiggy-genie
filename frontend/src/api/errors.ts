import { ApiError } from "./client";

/** User-facing text for any error. Never exposes error codes. */
export function friendlyError(e: unknown, fallback = "Something went wrong. Please try again."): string {
  if (!(e instanceof ApiError)) return fallback;
  if (e.code === "NETWORK_ERROR") return "We can't reach Twiggy right now. Check your connection and try again.";
  if (e.status === 429) return "Too many attempts. Please wait a moment and try again.";
  if (e.status >= 500) return fallback;
  return e.message || fallback;
}

/** Field a validation-style error belongs to, if the server named one. */
export const errorField = (e: unknown): string | null =>
  e instanceof ApiError && typeof e.details.field === "string" ? e.details.field : null;
