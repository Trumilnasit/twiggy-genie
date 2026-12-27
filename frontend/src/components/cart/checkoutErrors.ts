import { ApiError } from "../../api/client";

export interface CheckoutProblem {
  message: string;
  /** True when a fresh preview can fix it, so the page retries instead of showing a dead end. */
  refreshPreview: boolean;
}

/** Friendly wording for backend error codes during preview and place-order. */
export function describeCheckoutError(e: unknown): CheckoutProblem {
  const code = e instanceof ApiError ? e.code : "";
  switch (code) {
    case "CONFIRMATION_EXPIRED":
      return { message: "Your review timed out, so we refreshed it. Please check it again.", refreshPreview: true };
    case "CART_CHANGED":
      return { message: "Your cart changed, so we refreshed the review. Please check it again.", refreshPreview: true };
    case "WARNING_ACK_REQUIRED":
      return { message: "Please tick each box to confirm you understand the notices.", refreshPreview: false };
    case "ALLERGEN_CONFLICT":
    case "DIET_CONFLICT":
      return { message: "One item no longer fits your profile, we removed nothing, please review your cart.", refreshPreview: false };
    case "RESTAURANT_CLOSED":
      return { message: "This restaurant has just closed, so we can't place the order. Try another restaurant.", refreshPreview: false };
    case "CART_EMPTY":
      return { message: "Your cart is empty. Add something first.", refreshPreview: false };
    case "CONFIRMATION_ALREADY_USED":
      return { message: "This order was already placed. Check your orders for its status.", refreshPreview: false };
    default:
      return { message: e instanceof Error && e.message ? e.message : "Something went wrong. Please try again.", refreshPreview: false };
  }
}
