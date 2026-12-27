"""OpenAI-compatible Chat Completions client (Ollama, Groq, OpenRouter, Gemini) with normalized results and errors."""
import json
import time
from dataclasses import dataclass, field
from typing import AsyncIterator

import httpx

from app.llm.config import ModelSpec, api_key

# Tests can set this to an httpx.MockTransport; None means real network.
transport: httpx.AsyncBaseTransport | None = None

QUOTA_WORDS = ("quota", "exhausted", "credits")
# Yielded by chat_stream once, when the model starts a tool call (its text is then not the final answer).
TOOL_START = object()


class ProviderError(Exception):
    """kind: rate_limit, quota, model_gone, server, timeout, invalid_tool_call or bad_request."""

    def __init__(self, kind: str, message: str = "", retry_after: float | None = None):
        super().__init__(f"{kind}: {message}")
        self.kind = kind
        self.retry_after = retry_after


@dataclass
class ChatResult:
    content: str = ""
    tool_calls: list[dict] = field(default_factory=list)  # {id, name, arguments(dict)}
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: int = 0
    model_name: str = ""


def _body(spec: ModelSpec, messages: list[dict], tools: list[dict] | None, stream: bool, extra: dict | None) -> dict:
    body = {"model": spec.model, "messages": messages, "temperature": 0, "stream": stream}
    if tools:
        body["tools"] = tools
    if stream and spec.stream_usage:
        body["stream_options"] = {"include_usage": True}
    return {**body, **spec.extra, **(extra or {})}


def _url(spec: ModelSpec) -> str:
    return spec.base_url.rstrip("/") + "/chat/completions"
def _headers(spec: ModelSpec) -> dict:
    key = api_key(spec)
    return {"Authorization": f"Bearer {key}"} if key else {}


def _raise_for_status(resp: httpx.Response, text: str) -> None:
    if resp.status_code < 400:
        return
    retry_after = None
    try:
        retry_after = float(resp.headers.get("Retry-After", ""))
    except ValueError:
        pass
    if resp.status_code == 429:
        kind = "quota" if any(w in text.lower() for w in QUOTA_WORDS) else "rate_limit"
        raise ProviderError(kind, text[:200], retry_after)
    if resp.status_code == 404:
        raise ProviderError("model_gone", text[:200])  # retired or unknown model id
    if resp.status_code >= 500:
        raise ProviderError("server", f"HTTP {resp.status_code}", retry_after)
    raise ProviderError("bad_request", f"HTTP {resp.status_code} {text[:200]}")


def _parse_arguments(raw) -> dict:
    if isinstance(raw, dict):
        return raw
    try:
        args = json.loads(raw) if raw and raw.strip() else {}
    except (json.JSONDecodeError, AttributeError):
        raise ProviderError("invalid_tool_call", f"arguments are not valid JSON: {str(raw)[:100]}")
    if not isinstance(args, dict):
        raise ProviderError("invalid_tool_call", "arguments must be a JSON object")
    return args


def _tool_call(call_id: str | None, name: str, raw_args, index: int) -> dict:
    return {"id": call_id or f"call_{index}", "name": name, "arguments": _parse_arguments(raw_args)}


async def chat_once(spec: ModelSpec, messages: list[dict], tools: list[dict] | None = None,
                    extra: dict | None = None) -> ChatResult:
    start = time.monotonic()
    try:
        async with httpx.AsyncClient(timeout=spec.timeout_s, transport=transport) as client:
            resp = await client.post(_url(spec), headers=_headers(spec),
                                     json=_body(spec, messages, tools, False, extra))
    except httpx.TimeoutException as e:
        raise ProviderError("timeout", str(e))
    except httpx.HTTPError as e:
        raise ProviderError("server", f"connection failed: {e}")
    _raise_for_status(resp, resp.text)
    data = resp.json()
    message = data["choices"][0]["message"]
    calls = [_tool_call(c.get("id"), c["function"]["name"], c["function"].get("arguments"), i)
             for i, c in enumerate(message.get("tool_calls") or [])]
    usage = data.get("usage") or {}
    return ChatResult(message.get("content") or "", calls, usage.get("prompt_tokens", 0),
                      usage.get("completion_tokens", 0), int((time.monotonic() - start) * 1000), spec.name)


async def chat_stream(spec: ModelSpec, messages: list[dict], tools: list[dict] | None = None,
                      extra: dict | None = None) -> AsyncIterator[str | ChatResult | object]:
    """Yields text deltas, TOOL_START at the first tool-call fragment, then one final ChatResult."""
    start = time.monotonic()
    text, partial_calls, usage = [], {}, {}
    try:
        async with httpx.AsyncClient(timeout=spec.timeout_s, transport=transport) as client:
            async with client.stream("POST", _url(spec), headers=_headers(spec),
                                     json=_body(spec, messages, tools, True, extra)) as resp:
                if resp.status_code >= 400:
                    _raise_for_status(resp, (await resp.aread()).decode(errors="replace"))
                async for line in resp.aiter_lines():
                    if not line.startswith("data:") or line.strip() == "data: [DONE]":
                        continue
                    chunk = json.loads(line[5:])
                    # OpenAI-style servers put usage in the last chunk; Groq also sends it under x_groq.
                    usage = chunk.get("usage") or (chunk.get("x_groq") or {}).get("usage") or usage
                    for choice in chunk.get("choices") or []:
                        delta = choice.get("delta") or {}
                        if delta.get("content"):
                            text.append(delta["content"])
                            yield delta["content"]
                        for c in delta.get("tool_calls") or []:
                            if not partial_calls:
                                yield TOOL_START
                            index = c.get("index", 0)
                            known = partial_calls.get(index, {}).get("id")
                            if c.get("id") and known and c["id"] != known:
                                index = max(partial_calls) + 1  # some servers reuse index 0 for every call
                            slot = partial_calls.setdefault(index, {"id": None, "name": "", "args": ""})
                            slot["id"] = c.get("id") or slot["id"]
                            fn = c.get("function") or {}
                            slot["name"] += fn.get("name") or ""
                            slot["args"] += fn.get("arguments") or ""
    except httpx.TimeoutException as e:
        raise ProviderError("timeout", str(e))
    except httpx.HTTPError as e:
        raise ProviderError("server", f"connection failed: {e}")
    calls = [_tool_call(s["id"], s["name"], s["args"], i) for i, s in sorted(partial_calls.items())]
    yield ChatResult("".join(text), calls, usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0),
                     int((time.monotonic() - start) * 1000), spec.name)
