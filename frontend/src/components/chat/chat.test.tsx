import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, vi } from "vitest";
import type { Preview } from "../../api/client";
import { streamSSE, type SSEMessage } from "../../api/sse";
import ActivityStrip from "./ActivityStrip";
import { ToastProvider } from "../../ui";
import ChatPage from "./ChatPage";
import GroupChips from "./GroupChips";
import GroupInviteCard from "./GroupInviteCard";
import { RichText } from "./format";
import PreviewCard from "./PreviewCard";
vi.mock("../../api/sse", async (orig) => ({ ...(await orig<typeof import("../../api/sse")>()), connectEvents: vi.fn(() => () => {}), streamSSE: vi.fn() }));
vi.mock("../../auth/AuthContext", () => ({
  useAuth: () => ({ user: { name: "Priya Sharma", diet: "veg", allergens: ["peanut", "tree_nut"], city: "Pune" } }),
}));
vi.mock("../../cart/CartContext", () => ({ useCart: () => ({ cart: null, count: 0, refresh: vi.fn() }), notifyCartChanged: vi.fn() }));
const preview: Preview = {
  confirmation_id: "c1", expires_at: "2026-01-01T10:10:00Z", restaurant: { id: "R1", name: "Spice Hub" },
  lines: [{ dish_id: "D1", name: "Paneer Biryani", price: 250, quantity: 10, line_total: 2500 }],
  total: 2500, eta_minutes: 35, address: "Koregaon Park, Pune", warnings: ["OVER_BUDGET", "HIGH_VALUE"],
  over_budget_by: 2100, payment_note: "", summary: "", profile_applied: { diet: "veg", allergens: [], budget: 400, address: "" },
};
const noop = () => {};
const card = (over: Partial<Parameters<typeof PreviewCard>[0]> = {}) =>
  render(<PreviewCard preview={preview} active secondStep={false} onConfirm={noop} onChange={noop} onCancel={noop} {...over} />);
const mockStream = vi.mocked(streamSSE);
const script = (...events: [string, unknown][]) =>
  mockStream.mockImplementationOnce(async (_u, _i, on) => { events.forEach(([event, data]) => on({ event, data } as SSEMessage)); });
const renderChat = () => render(<MemoryRouter><ChatPage /></MemoryRouter>);
const type = (text: string) => {
  fireEvent.change(screen.getByLabelText("Message"), { target: { value: text } });
  fireEvent.keyDown(screen.getByLabelText("Message"), { key: "Enter" });
};
afterEach(() => { vi.unstubAllGlobals(); mockStream.mockReset(); localStorage.clear(); });
beforeEach(() => {
  vi.stubGlobal("fetch", vi.fn(async (url: string) =>
    new Response(JSON.stringify(url === "/api/preferences" ? { suggestion: null } : {}), { status: 200 })));
});
test("preview card shows friendly warnings and confirm calls the handler", () => {
  const onConfirm = vi.fn();
  card({ onConfirm });
  expect(screen.getByText("This is ₹2,100 above your usual budget.")).toBeInTheDocument();
  expect(screen.getByText(/high-value order \(above ₹2,000\)/)).toBeInTheDocument();
  expect(screen.getByText("Pay on delivery")).toBeInTheDocument();
  expect(screen.getByText("Priya Sharma")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Confirm order" }));
  expect(onConfirm).toHaveBeenCalledOnce();
});
test("second warning step asks for one more confirmation", () => {
  card({ secondStep: true });
  expect(screen.getByText(/confirm once more/)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Yes, place this order" })).toBeInTheDocument();
});
test("stale preview card has disabled buttons", () => {
  card({ active: false });
  expect(screen.getByRole("button", { name: "Confirm order" })).toBeDisabled();
  expect(screen.getByText("This summary is no longer active.")).toBeInTheDocument();
});
test("activity strip is a collapsed customer summary with plain-language steps only", () => {
  const trace = { tool: "search_restaurants", args_summary: "query=biryani", result_summary: "3 restaurants", duration_ms: 42, ok: true };
  render(<ActivityStrip traces={[trace, { ...trace, tool: "add_to_cart", result_summary: "added 1 item" }]} />);
  expect(screen.getByText("Looked at 3 restaurants · Added 1 item")).toBeInTheDocument();
  expect(screen.queryByText("Looked at restaurants")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "What Genie did" }));
  expect(screen.getByText("Looked at restaurants")).toBeInTheDocument();
  expect(screen.queryByText(/search_restaurants|query=|ms$/)).toBeNull();
  expect(screen.queryByRole("button", { name: "Advanced" })).toBeNull();
});
test("rich text shows fenced code as plain text and hides markdown symbols", () => {
  const { container } = render(<RichText text={"## Plan\nTry *this* one\n```js\n<b>x</b>\n```"} />);
  expect(container.querySelector("pre")).toHaveTextContent("<b>x</b>");
  expect(container.querySelector("pre b")).toBeNull();
  expect(container.querySelector("em")).toHaveTextContent("this");
  expect(container).not.toHaveTextContent(/[#*`]/);
});
test("rich text renders bold and lists without raw asterisks", () => {
  const { container } = render(<RichText text={"Try **Masala Dosa**\n- Idli\n- Vada"} />);
  expect(container.querySelector("strong")).toHaveTextContent("Masala Dosa");
  expect(container.querySelectorAll("li")).toHaveLength(2);
  expect(container).not.toHaveTextContent("*");
});
test("empty state greets by first name, shows profile safety line and starters", async () => {
  renderChat();
  expect(screen.getByText("Hi Priya, what are you craving?")).toBeInTheDocument();
  expect(screen.getByText(/never add dishes with peanut, tree nut/)).toBeInTheDocument();
  expect(screen.getByText("Dessert under ₹150")).toBeInTheDocument();
  await waitFor(() => expect(fetch).toHaveBeenCalled());
});
test("suggestions headline and prompts show first when the API returns them", async () => {
  vi.stubGlobal("fetch", vi.fn(async (url: string) => new Response(JSON.stringify(
    url === "/api/suggestions" ? { headline: "Chilly evening in Pune - how about something warm?", prompts: ["Hot masala chai and snacks", "A warm veg soup", "Piping hot biryani"] }
      : url === "/api/preferences" ? { suggestion: null } : {}), { status: 200 })));
  renderChat();
  expect(await screen.findByText("Chilly evening in Pune - how about something warm?")).toBeInTheDocument();
  expect(screen.getByText("A warm veg soup")).toBeInTheDocument();
});
test("falls back to the static starters when suggestions fail", async () => {
  vi.stubGlobal("fetch", vi.fn(async (url: string) => new Response(JSON.stringify({}), { status: url === "/api/suggestions" ? 404 : 200 })));
  renderChat();
  expect(await screen.findByText("Dessert under ₹150")).toBeInTheDocument();
});
test("the model is received silently and never shown to the customer", async () => {
  script(["model", { model_name: "local-qwen3-14b", failovers: [{ model: "x", reason: "y" }] }], ["token", { text: "Here you go" }], ["done", { conversation_id: "c" }]);
  const { container } = renderChat();
  type("hello");
  expect(await screen.findByText("Here you go")).toBeInTheDocument();
  expect(container.textContent).not.toMatch(/answered by|qwen|failover/i);
});
test("a reset event clears the partial answer before the final text", async () => {
  script(["token", { text: "draft answer" }], ["reset", {}], ["token", { text: "final answer" }], ["done", { conversation_id: "c" }]);
  renderChat();
  type("hello");
  expect(await screen.findByText("final answer")).toBeInTheDocument();
  expect(screen.queryByText("draft answer")).toBeNull();
});
test("confirm sends a confirm action for the active preview", async () => {
  script(["preview", preview], ["state", { state: "PREVIEW_SHOWN" }], ["done", { conversation_id: "c" }]);
  script(["done", { conversation_id: "c" }]);
  renderChat();
  type("order biryani");
  fireEvent.click(await screen.findByRole("button", { name: "Confirm order" }));
  await waitFor(() => expect(mockStream).toHaveBeenCalledTimes(2));
  expect(JSON.parse(mockStream.mock.calls[1][1].body as string).action).toEqual({ type: "confirm", confirmation_id: "c1" });
});
test("an error shows a friendly message with Retry that resends without duplicating the question", async () => {
  script(["error", { message: "boom" }], ["done", { conversation_id: "c" }]);
  script(["token", { text: "back again" }], ["done", { conversation_id: "c" }]);
  renderChat();
  type("hello");
  expect(await screen.findByText(/Your cart is safe/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: /Retry/ }));
  expect(await screen.findByText("back again")).toBeInTheDocument();
  expect(screen.getAllByText("hello")).toHaveLength(1);
});
test("SSE reader parses events split across chunks", async () => {
  const { streamSSE: real } = await vi.importActual<typeof import("../../api/sse")>("../../api/sse");
  const encoder = new TextEncoder();
  const chunks = ['event: token\ndata: {"text":"Hel', 'lo"}\n\nevent: done\ndata: {"conversation_id":"c"}\n\n'];
  const body = new ReadableStream({
    start(controller) {
      chunks.forEach((c) => controller.enqueue(encoder.encode(c)));
      controller.close();
    },
  });
  vi.stubGlobal("fetch", vi.fn(async () => new Response(body, { status: 200 })));
  const seen: unknown[] = [];
  await real("/api/chat", {}, (m) => seen.push(m));
  expect(seen).toEqual([
    { event: "token", data: { text: "Hello" } },
    { event: "done", data: { conversation_id: "c" } },
  ]);
});
test("empty state offers the Order with friends starter", async () => {
  renderChat();
  expect(screen.getAllByRole("button", { name: /Order with friends/ }).length).toBeGreaterThan(0);
  expect(screen.getByText(/Tip: type "share my cart with friends"/)).toBeInTheDocument();
  await waitFor(() => expect(fetch).toHaveBeenCalled());
});
test("group invite card shows the link, copies it and opens the group", async () => {
  const writeText = vi.fn().mockResolvedValue(undefined);
  vi.stubGlobal("navigator", { ...navigator, clipboard: { writeText } });
  render(<MemoryRouter><ToastProvider><GroupInviteCard group={{ group_id: "G1", share_url: "http://x/join/abc", share_path: "/join/abc",
    restaurant: "Spice Hub", expires_at: new Date(Date.now() + 90 * 60000).toISOString() }} /></ToastProvider></MemoryRouter>);
  expect(screen.getByLabelText("Invite link")).toHaveValue(`${window.location.origin}/join/abc`);
  expect(screen.getByRole("link", { name: "Open group order" })).toHaveAttribute("href", "/group/G1");
  fireEvent.click(screen.getByRole("button", { name: "Copy link" }));
  await waitFor(() => expect(writeText).toHaveBeenCalledWith(`${window.location.origin}/join/abc`));
});
test("a group event renders the invite card in the thread", async () => {
  script(["group", { group_id: "G1", share_url: "http://x/join/abc", share_path: "/join/abc", restaurant: "Spice Hub", expires_at: new Date(Date.now() + 60000).toISOString() }],
    ["token", { text: "Here's your group order link for Spice Hub." }], ["done", { conversation_id: "c" }]);
  render(<MemoryRouter><ToastProvider><ChatPage /></ToastProvider></MemoryRouter>);
  type("share my cart with friends");
  expect(await screen.findByLabelText("Invite link")).toBeInTheDocument();
});

test("group chips differ by cart and fill the box without sending", async () => {
  const onPick = vi.fn();
  const { rerender } = render(<GroupChips hasCart={false} onPick={onPick} />);
  expect(screen.getAllByRole("button")).toHaveLength(1);
  rerender(<GroupChips hasCart onPick={onPick} />);
  expect(screen.getAllByRole("button").map((b) => b.textContent)).toEqual(["Share my cart with friends", "Start a group order", "Dosto ke saath order karna hai"]);
  fireEvent.click(screen.getByRole("button", { name: "Start a group order" }));
  expect(onPick).toHaveBeenCalledWith("Start a group order");
});
test("clicking a chip in the chat fills the input and does not send", async () => {
  renderChat();
  fireEvent.click(screen.getByRole("button", { name: "Order with friends from a restaurant" }));
  expect(screen.getByLabelText("Message")).toHaveValue("Order with friends from a restaurant");
  expect(mockStream).not.toHaveBeenCalled();
  await waitFor(() => expect(fetch).toHaveBeenCalled());
});
