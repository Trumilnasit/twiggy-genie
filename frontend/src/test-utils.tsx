import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import App from "./App";

export const baseUser = {
  id: "u1", name: "Asha Rao", email: "asha@example.com", onboarded: true, city: "Pune", neighbourhood: "Koregaon Park",
  address_line: "12 Lane 5", address: "12 Lane 5, Koregaon Park, Pune", lat: 0, lng: 0, diet: "veg", allergens: ["peanut"], default_budget: 400,
};

export type Reply = [status: number, body: unknown];
export type Handler = Reply | ((body: any) => Reply);
export interface Call { method: string; url: string; body: any }

/** Stubs fetch with "METHOD /path" keys. Unknown routes return an empty cart-like object. */
export function mockApi(routes: Record<string, Handler>) {
  const calls: Call[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const method = init?.method ?? "GET";
    const body = init?.body ? JSON.parse(init.body as string) : undefined;
    calls.push({ method, url, body });
    const handler = routes[`${method} ${url}`] ?? routes[`${method} ${url.split("?")[0]}`] ?? [200, { lines: [], item_count: 0 }];
    const [status, json] = typeof handler === "function" ? handler(body) : handler;
    return new Response(JSON.stringify(json), { status });
  }));
  return calls;
}

export const renderApp = (path: string) => render(<MemoryRouter initialEntries={[path]}><App /></MemoryRouter>);

export const apiError = (status: number, code: string, message: string, field?: string): Reply => [
  status, { error: { code, message, details: field ? { field } : {} } },
];
