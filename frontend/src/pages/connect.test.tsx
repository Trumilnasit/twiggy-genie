import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, vi } from "vitest";
import { baseUser, mockApi, renderApp } from "../test-utils";
vi.mock("../api/sse", () => ({ connectEvents: vi.fn(() => () => {}) }));
const future = new Date(Date.now() + 6 * 86400000).toISOString();
function setup() {
  localStorage.setItem("twiggy_token", "t");
  let tokens: unknown[] = [];
  const calls = mockApi({
    "GET /api/me": [200, baseUser],
    "GET /api/tokens": () => [200, { tokens }],
    "POST /api/tokens": () => {
      tokens = [{ id: "abcdef1234", expires_at: future, revoked: false }];
      return [200, { id: "abcdef1234", token: "tw_secret_value", expires_at: future }];
    },
    "DELETE /api/tokens/abcdef1234": () => { tokens = [{ id: "abcdef1234", expires_at: future, revoked: true }]; return [200, {}]; },
  });
  renderApp("/connect");
  return calls;
}
afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});
test("a new token is shown once, fills the client snippet, and is gone after dismissing", async () => {
  setup();
  expect(await screen.findByText(/replace <your-personal-token>/i)).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText(/Label/), { target: { value: "My laptop" } });
  fireEvent.click(screen.getByRole("button", { name: "Generate token" }));
  expect(await screen.findByTestId("new-token")).toHaveTextContent("tw_secret_value");
  expect(screen.getByText(/shown only once/)).toBeInTheDocument();
  expect(screen.getByText(/Authorization: Bearer tw_secret_value/)).toBeInTheDocument();
  expect(await screen.findByText(/My laptop/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "I've saved it" }));
  expect(screen.queryByText("tw_secret_value")).toBeNull();
  expect(screen.getByText(/Authorization: Bearer <your-personal-token>/)).toBeInTheDocument();
});
test("revoking asks for confirmation first", async () => {
  const calls = setup();
  fireEvent.click(await screen.findByRole("button", { name: "Generate token" }));
  fireEvent.click(await screen.findByRole("button", { name: /^Revoke / }));
  const dialog = await screen.findByRole("dialog", { name: "Revoke this token?" });
  expect(calls.some((c) => c.method === "DELETE")).toBe(false);
  fireEvent.click(within(dialog).getByRole("button", { name: "Revoke token" }));
  await waitFor(() => expect(calls.some((c) => c.method === "DELETE")).toBe(true));
  expect(await screen.findByText("Revoked")).toBeInTheDocument();
});
test("lists the client tabs and the eight tools", async () => {
  setup();
  fireEvent.click(await screen.findByRole("tab", { name: "Cursor" }));
  expect(screen.getByText(/\.cursor\/mcp\.json/)).toBeInTheDocument();
  expect(screen.getByText("cancel_order")).toBeInTheDocument();
});
