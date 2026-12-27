import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, vi } from "vitest";
import type { ConversationSummary } from "../../api/chatTypes";
import ChatPage from "./ChatPage";
import { groupConversations, relativeTime } from "./conversations";

vi.mock("../../api/sse", async (orig) => ({ ...(await orig<typeof import("../../api/sse")>()), connectEvents: vi.fn(() => () => {}), streamSSE: vi.fn() }));
vi.mock("../../auth/AuthContext", () => ({ useAuth: () => ({ user: { name: "Priya Sharma", diet: "veg", allergens: [], city: "Pune" } }) }));
vi.mock("../../cart/CartContext", () => ({ useCart: () => ({ cart: null, count: 0, refresh: vi.fn() }), notifyCartChanged: vi.fn() }));

const NOW = new Date(2026, 11, 26, 15, 0);
const hoursAgo = (h: number) => new Date(NOW.getTime() - h * 3_600_000).toISOString();
const conv = (id: string, title: string, updated_at: string): ConversationSummary => ({ id, title, updated_at, preview: "", message_count: 2 });
const LIST = [
  conv("c1", "Veg dinner under 300", hoursAgo(1)),
  conv("c2", "Spicy biryani", hoursAgo(26)),
  conv("c3", "Dessert ideas", hoursAgo(24 * 4)),
  conv("c4", "Old lunch plan", hoursAgo(24 * 30)),
];
const HISTORY: Record<string, { role: string; content: string }[]> = {
  c1: [{ role: "user", content: "Veg dinner under 300" }, { role: "assistant", content: "Here are two options." }],
  c2: [{ role: "user", content: "Spicy biryani" }, { role: "assistant", content: "Try the Hyderabadi one." }],
};
let calls: { method: string; url: string }[];

function stubApi(list: ConversationSummary[] = LIST) {
  calls = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const method = init?.method ?? "GET";
    calls.push({ method, url });
    const json = (body: unknown, status = 200) => new Response(body === null ? null : JSON.stringify(body), { status });
    if (url === "/api/chat/conversations" && method === "GET") return json(list);
    if (url === "/api/chat/conversations" && method === "POST") return json({ id: "new1", title: "New chat", updated_at: null, preview: "", message_count: 0 }, 201);
    if (url.startsWith("/api/chat/conversations/") && method === "DELETE") return json(null, 204);
    if (url.startsWith("/api/chat/conversations/") && method === "PATCH") return json({});
    if (url.startsWith("/api/chat/history")) {
      const id = new URLSearchParams(url.split("?")[1]).get("conversation_id")!;
      return json({ conversation_id: id, state: "BROWSING", last_preview: null,
        messages: (HISTORY[id] ?? []).map((m, i) => ({ id: `${id}-${i}`, ...m })) });
    }
    return json(url === "/api/preferences" ? { suggestion: null } : {});
  }));
}
const renderChat = () => render(<MemoryRouter><ChatPage /></MemoryRouter>);

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] });  // only the clock: the fixed dates above must match what the page sees as "now"
  vi.setSystemTime(NOW);
  stubApi();
});
afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); localStorage.clear(); });

test("conversations are grouped by Today, Yesterday, Previous 7 days and Older", () => {
  const groups = groupConversations(LIST, NOW);
  expect(groups.map((g) => [g.label, g.items.map((c) => c.id)])).toEqual([
    ["Today", ["c1"]], ["Yesterday", ["c2"]], ["Previous 7 days", ["c3"]], ["Older", ["c4"]],
  ]);
  expect(relativeTime(hoursAgo(1), NOW)).toBe("1 h ago");
  expect(relativeTime(hoursAgo(26), NOW)).toBe("Yesterday");
});

test("the sidebar lists the chats in their sections with titles", async () => {
  renderChat();
  const nav = await screen.findByRole("navigation", { name: "Chat history" });
  expect(await within(nav).findByText("Veg dinner under 300")).toBeInTheDocument();
  for (const label of ["Today", "Yesterday", "Previous 7 days", "Older"]) expect(within(nav).getByRole("region", { name: label })).toBeInTheDocument();
});

test("clicking a chat loads its history once; switching replaces the thread without duplicates", async () => {
  renderChat();
  fireEvent.click(await screen.findByText("Spicy biryani"));
  expect(await screen.findByText("Try the Hyderabadi one.")).toBeInTheDocument();
  fireEvent.click(screen.getByText("Veg dinner under 300"));
  expect(await screen.findByText("Here are two options.")).toBeInTheDocument();
  expect(screen.queryByText("Try the Hyderabadi one.")).toBeNull();
  expect(screen.getAllByText("Veg dinner under 300").filter((el) => el.closest("[role=log]"))).toHaveLength(1);
  expect(localStorage.getItem("twiggy_conversation")).toBe("c1");
});

test("New chat creates a conversation and shows the empty state", async () => {
  localStorage.setItem("twiggy_conversation", "c1");
  renderChat();
  expect(await screen.findByText("Here are two options.")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "New chat" }));
  expect(await screen.findByText("Hi Priya, what are you craving?")).toBeInTheDocument();
  expect(screen.queryByText("Here are two options.")).toBeNull();
  await waitFor(() => expect(localStorage.getItem("twiggy_conversation")).toBe("new1"));
  expect(calls).toContainEqual({ method: "POST", url: "/api/chat/conversations" });
});

test("delete asks for confirmation first, and Keep chat leaves it alone", async () => {
  renderChat();
  fireEvent.click(await screen.findByRole("button", { name: "Options for Spicy biryani" }));
  fireEvent.click(screen.getByRole("menuitem", { name: "Delete" }));
  const dialog = screen.getByRole("dialog", { name: "Delete this chat?" });
  expect(calls.some((c) => c.method === "DELETE")).toBe(false);
  fireEvent.click(within(dialog).getByRole("button", { name: "Keep chat" }));
  expect(calls.some((c) => c.method === "DELETE")).toBe(false);
  fireEvent.click(screen.getByRole("button", { name: "Options for Spicy biryani" }));
  fireEvent.click(screen.getByRole("menuitem", { name: "Delete" }));
  fireEvent.click(screen.getByRole("button", { name: "Delete chat" }));
  await waitFor(() => expect(screen.queryByText("Spicy biryani")).toBeNull());
  expect(calls).toContainEqual({ method: "DELETE", url: "/api/chat/conversations/c2" });
});

test("rename saves the new title", async () => {
  renderChat();
  fireEvent.click(await screen.findByRole("button", { name: "Options for Dessert ideas" }));
  fireEvent.click(screen.getByRole("menuitem", { name: "Rename" }));
  const input = screen.getByLabelText("Chat name");
  fireEvent.change(input, { target: { value: "Sweet tooth" } });
  fireEvent.keyDown(input, { key: "Enter" });
  expect(await screen.findByText("Sweet tooth")).toBeInTheDocument();
  expect(calls).toContainEqual({ method: "PATCH", url: "/api/chat/conversations/c3" });
});
