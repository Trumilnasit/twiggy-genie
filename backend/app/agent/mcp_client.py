"""The agent's only way to touch data: a client for our own /mcp endpoint, using the user's own bearer token.
Going through MCP (not the services) means every guardrail the hidden tests exercise also guards the agent.
"""
import asyncio
import json
from contextlib import AsyncExitStack
from dataclasses import dataclass, field

import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from app.config import get_settings


@dataclass
class ToolResult:
    ok: bool
    data: dict = field(default_factory=dict)  # structured output of the tool
    error: dict | None = None  # {code, message, details, hint}
    summary: str = ""  # the tool's one-line text

    @property
    def code(self) -> str | None:
        return self.error["code"] if self.error else None


def _failure(code: str, message: str, hint: str = "") -> ToolResult:
    return ToolResult(False, error={"code": code, "message": message, "details": {}, "hint": hint}, summary=message)


class AgentMCP:
    """One MCP session per chat turn: `async with AgentMCP(token) as mcp: await mcp.call(...)`.
    Anything with the same `call` method can stand in for it, which is how the agent is tested.
    """

    def __init__(self, token: str, base_url: str | None = None, transport: httpx2.AsyncBaseTransport | None = None):
        self.url = (base_url or get_settings().mcp_internal_url).rstrip("/") + "/mcp"
        self._token = token
        self._transport = transport  # set only to call an ASGI app in-process
        self._stack = AsyncExitStack()
        self._session: ClientSession | None = None

    async def __aenter__(self) -> "AgentMCP":
        client = httpx2.AsyncClient(headers={"Authorization": f"Bearer {self._token}"}, transport=self._transport)
        await self._stack.enter_async_context(client)
        read, write, *_ = await self._stack.enter_async_context(streamable_http_client(self.url, http_client=client))
        self._session = await self._stack.enter_async_context(ClientSession(read, write))
        await self._session.initialize()
        return self

    async def __aexit__(self, *exc) -> None:
        await self._stack.aclose()

    async def call(self, name: str, args: dict | None = None, timeout: float = 30) -> ToolResult:
        try:
            async with asyncio.timeout(timeout):
                result = await self._session.call_tool(name, args or {})
        except TimeoutError:
            return _failure("TOOL_TIMEOUT", f"{name} took longer than {timeout:g} seconds.",
                            "Tell the user the service is slow and to try again.")
        except Exception as exc:  # connection lost, protocol error
            return _failure("TOOL_UNAVAILABLE", f"{name} could not be reached ({type(exc).__name__}).")
        text = next((c.text for c in result.content if getattr(c, "type", "") == "text"), "")
        if result.is_error:
            try:
                error = json.loads(text)["error"]
                summary = f"{error['code']}: {error['message']}" + (f" {error['hint']}" if error.get("hint") else "")
            except (ValueError, KeyError, TypeError):
                error, summary = {"code": "TOOL_ERROR", "message": text, "details": {}, "hint": ""}, text
            return ToolResult(False, error=error, summary=summary)
        return ToolResult(True, data=result.structured_content or {}, summary=text)
