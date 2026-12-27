import { screen, within } from "@testing-library/react";
import { afterEach, vi } from "vitest";
import { baseUser, mockApi, renderApp } from "../test-utils";

vi.mock("../api/sse", () => ({ connectEvents: vi.fn(() => () => {}), streamSSE: vi.fn() }));

function setup(path: string) {
  localStorage.setItem("twiggy_token", "t");
  mockApi({
    "GET /api/me": [200, baseUser],
    "GET /api/neighbourhoods": [200, { neighbourhoods: [] }],
    "GET /api/chat/conversations": [200, []],
  });
  renderApp(path);
}
afterEach(() => { vi.unstubAllGlobals(); localStorage.clear(); });

test("the main navigation and the mobile tab bar no longer list Connect", async () => {
  setup("/chat");
  const main = await screen.findByRole("navigation", { name: "Main" });
  expect(within(main).getAllByRole("link").map((l) => l.textContent)).toEqual(["Genie", "Browse", "Orders", "Profile"]);
  expect(within(screen.getByRole("navigation", { name: "Sections" })).queryByText("Connect")).toBeNull();
});

test("Profile has a For developers card that links to /connect", async () => {
  setup("/profile");
  const link = await screen.findByRole("link", { name: "Use Twiggy from an AI assistant (MCP)" });
  expect(link).toHaveAttribute("href", "/connect");
  expect(screen.getByRole("region", { name: "For developers" })).toBeInTheDocument();
});

test("the /connect page still works", async () => {
  setup("/connect");
  expect(await screen.findByRole("heading", { name: "Use Twiggy from your AI assistant" })).toBeInTheDocument();
});
