import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, vi } from "vitest";
import { baseUser, mockApi, renderApp } from "../../test-utils";

const line = (id: string, name: string, price: number, quantity: number) =>
  ({ dish_id: id, name, price, quantity, veg_type: "veg", line_total: price * quantity });

const group = (overrides: Record<string, unknown> = {}) => ({
  id: "G1", status: "OPEN", restaurant: { id: "R1", name: "Spice Hub" }, host: { name: "Priya" },
  invite_code: "abcDEF123456", share_url: "/join/abcDEF123456", expires_at: new Date(Date.now() + 90 * 60000).toISOString(),
  members: [
    { member_id: "M1", name: "Priya", is_host: true, is_you: false, items: [line("D2", "Paneer Tikka", 200, 1)], subtotal: 200 },
    { member_id: "M2", name: "Asha Rao", is_host: false, is_you: true, items: [], subtotal: 0 },
  ],
  total: 200, your_member_id: "M2", is_host: false, order_id: null, review: null, ...overrides,
});

const menu = {
  restaurant: { id: "R1", name: "Spice Hub", cuisine: "North Indian", rating: 4.4, is_open: true, distance_km: 2, deliverable: true, description: "" },
  dishes: [
    { id: "D1", name: "Satay", price: 250, veg_type: "veg", jain_friendly: false, spice_level: 2, allergens: ["peanut"], eta_minutes: 25,
      prep_minutes: 15, rating: 4, safe: false, reasons: ["Contains peanut, based on the restaurant's listed allergens."] },
    { id: "D2", name: "Paneer Tikka", price: 200, veg_type: "veg", jain_friendly: false, spice_level: 2, allergens: [], eta_minutes: 25,
      prep_minutes: 15, rating: 4.5, safe: true, reasons: [] },
  ],
  profile_applied: { diet: "veg", allergens: ["peanut"], budget: 400, address: "Pune" },
};

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
  sessionStorage.clear();
});

function openGroup(g: ReturnType<typeof group>, extra: Parameters<typeof mockApi>[0] = {}) {
  localStorage.setItem("twiggy_token", "t");
  return mockApi({
    "GET /api/me": [200, baseUser], "GET /health": [200, { status: "ok" }],
    "GET /api/groups/G1": [200, g], "GET /api/groups/G1/menu": [200, menu], ...extra,
  });
}

test("share card copies the full invite link", async () => {
  const writeText = vi.fn().mockResolvedValue(undefined);
  vi.stubGlobal("navigator", { ...navigator, clipboard: { writeText } });
  openGroup(group());
  renderApp("/group/G1");
  fireEvent.click(await screen.findByRole("button", { name: "Copy link" }));
  await waitFor(() => expect(writeText).toHaveBeenCalledWith(`${window.location.origin}/join/abcDEF123456`));
  expect(screen.getByText("Friends sign in and add their own food. Everyone's allergies are respected.")).toBeInTheDocument();
});

test("member sees their own unsafe dish disabled and adds a safe one", async () => {
  const calls = openGroup(group(), { "POST /api/groups/G1/items": [200, group()] });
  renderApp("/group/G1");
  expect(await screen.findByRole("button", { name: "Add Satay" })).toBeDisabled();
  expect(screen.getByText(/Not suitable: Contains peanut/)).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Checkout group order" })).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Add Paneer Tikka" }));
  await waitFor(() => expect(calls.some((c) => c.method === "POST" && c.url === "/api/groups/G1/items")).toBe(true));
  expect(calls.find((c) => c.url === "/api/groups/G1/items")?.body).toEqual({ dish_id: "D2", quantity: 1, mode: "add" });
});

test("host checks out, reviews and places the group order", async () => {
  const hostView = group({ is_host: true, your_member_id: "M1",
    members: group().members.map((m) => ({ ...m, is_you: m.is_host })) });
  const review = { confirmation_id: "gconf_x", expires_at: new Date(Date.now() + 600000).toISOString(), restaurant: hostView.restaurant,
    lines: [line("D2", "Paneer Tikka", 200, 1)], total: 200, eta_minutes: 30, address: "Pune", warnings: [] };
  const calls = openGroup(hostView, {
    "POST /api/groups/G1/checkout": [200, { ...hostView, status: "LOCKED", review }],
    "POST /api/groups/G1/place": [200, { order_id: "order-abc123", eta_minutes: 30, total: 200, restaurant: hostView.restaurant }],
  });
  renderApp("/group/G1");
  fireEvent.click(await screen.findByRole("button", { name: "Checkout group order" }));
  expect(await screen.findByRole("heading", { name: "Review the group order" })).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Place group order" }));
  expect(await screen.findByText("Order placed!")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Track order" })).toBeInTheDocument();
  expect(calls.find((c) => c.url === "/api/groups/G1/place")?.body).toEqual({ confirmation_id: "gconf_x", acknowledge_warnings: [] });
});

test("signed-out friend sees who invited them and a sign-in button", async () => {
  mockApi({ "GET /api/groups/invite/abcDEF123456": [200, { host_name: "Priya", restaurant: { id: "R1", name: "Spice Hub" }, status: "OPEN", expires_at: "" }] });
  renderApp("/join/abcDEF123456");
  expect(await screen.findByRole("heading", { name: "Priya invited you to a group order" })).toBeInTheDocument();
  expect(screen.getByText("Spice Hub")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
  expect(sessionStorage.getItem("twiggy_pending_invite")).toBe("abcDEF123456");
});
