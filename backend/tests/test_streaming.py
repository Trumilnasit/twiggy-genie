"""Streaming of the final answer: deltas are forwarded before the step finishes, tool-call text never stays."""
import asyncio
from app.agent.loop import TurnContext, run_turn
from app.agent.state import State
from app.api.routes_commerce import get_preferences
from app.llm.providers import ChatResult
from app.llm.router import RouterResult
from tests.conftest import make_user

ANSWER = "I can search restaurants, build your cart and show a preview before ordering."


class ScriptedRouter:
    """Yields scripted router events; `gate` holds the step open so a test can look at what was already sent."""
    def __init__(self, script, gate=None):
        self.script, self.gate = script, gate

    async def chat_stream(self, messages, tools=None, validate_tools=None):
        for kind, data in self.script:
            if kind == "gate":
                await self.gate.wait()
                continue
            yield kind, data
        calls = [{"id": "c1", "name": "ask_clarification", "arguments": {"question": "Which cuisine?"}}] if self.calls else []
        yield "done", RouterResult(ChatResult(ANSWER, calls), "fake")

    calls = False


def make_ctx(router):
    return TurnContext(router, None, {"diet": "veg", "allergens": []}, {}, [], "hi", State.BROWSING)


def test_text_is_forwarded_before_the_step_completes():
    async def scenario():
        gate = asyncio.Event()
        script = [("token", ANSWER[:30]), ("token", ANSWER[30:60]), ("gate", None), ("token", ANSWER[60:])]
        events, agen = [], run_turn(make_ctx(ScriptedRouter(script, gate)))
        task = asyncio.create_task(_collect(agen, events))
        await asyncio.sleep(0.05)
        before_end = "".join(d["text"] for n, d in events if n == "token")
        gate.set()
        await task
        return before_end, events

    before_end, events = asyncio.run(scenario())
    assert before_end and before_end == ANSWER[:60]
    assert "".join(d["text"] for n, d in events if n == "token") == ANSWER


def test_text_sent_before_a_tool_call_is_cleared():
    async def scenario():
        router = ScriptedRouter([("token", ANSWER[:40]), ("tool_start", {})])
        router.calls = True
        events = []
        await _collect(run_turn(make_ctx(router)), events)
        return events

    events = asyncio.run(scenario())
    names = [n for n, _ in events]
    assert names.count("reset") == 1
    assert events[names.index("reset") + 1] == ("token", {"text": "Which cuisine?"})  # only the question stays


def test_preferences_route_has_no_suggestion_for_a_new_user(session):
    assert get_preferences(make_user(session), session) == {"suggestion": None}


async def _collect(agen, events):
    async for event in agen:
        events.append(event)


def test_groq_usage_in_the_last_chunk_is_read():
    import asyncio, json
    import httpx
    from app.llm import providers
    from app.llm.config import ModelSpec
    chunks = [{"choices": [{"delta": {"content": "hi"}}]},
              {"choices": [], "x_groq": {"usage": {"prompt_tokens": 12, "completion_tokens": 3}}}]
    body = "".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n"
    providers.transport = httpx.MockTransport(lambda request: httpx.Response(200, text=body))
    spec = ModelSpec(name="g", base_url="http://x", model="m", native_tools=True)

    async def last():
        return [item async for item in providers.chat_stream(spec, [])][-1]

    try:
        result = asyncio.run(last())
    finally:
        providers.transport = None
    assert (result.input_tokens, result.output_tokens) == (12, 3)
