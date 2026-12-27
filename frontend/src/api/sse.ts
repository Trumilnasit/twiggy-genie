import { tokenStore } from "./client";

export interface SSEMessage {
  event: string;
  data: unknown;
}

function parseBlock(block: string): SSEMessage | null {
  let event = "message";
  const data: string[] = [];
  for (const line of block.split("\n")) {
    if (line.startsWith(":")) continue;
    if (line.startsWith("event:")) event = line.slice(6).trim();
    else if (line.startsWith("data:")) data.push(line.slice(5).replace(/^ /, ""));
  }
  if (data.length === 0) return null;
  const text = data.join("\n");
  try {
    return { event, data: JSON.parse(text) };
  } catch {
    return { event, data: text };
  }
}

/** Reads an SSE response body until it ends or `signal` aborts. Events may be split across chunks. */
export async function streamSSE(
  url: string,
  init: RequestInit,
  onEvent: (message: SSEMessage) => void,
): Promise<void> {
  const headers = new Headers(init.headers);
  const token = tokenStore.get();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  headers.set("Accept", "text/event-stream");
  const response = await fetch(url, { ...init, headers });
  if (!response.ok || !response.body) throw new Error(`Stream failed (${response.status}).`);
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");
    let end: number;
    while ((end = buffer.indexOf("\n\n")) !== -1) {
      const message = parseBlock(buffer.slice(0, end));
      buffer = buffer.slice(end + 2);
      if (message) onEvent(message);
    }
  }
}

/** Keeps GET /api/events open, reconnecting with exponential backoff. Returns a function that stops it. */
export function connectEvents(onEvent: (message: SSEMessage) => void): () => void {
  const controller = new AbortController();
  (async () => {
    let delay = 1000;
    while (!controller.signal.aborted) {
      try {
        await streamSSE("/api/events", { signal: controller.signal }, (m) => {
          delay = 1000;
          onEvent(m);
        });
      } catch {
        if (controller.signal.aborted) return;
      }
      await new Promise((resolve) => setTimeout(resolve, delay));
      delay = Math.min(delay * 2, 30000);
    }
  })();
  return () => controller.abort();
}
