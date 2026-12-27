import asyncio
import json
import logging
import httpx
import pytest
from app.llm import providers
from app.llm.config import ModelSpec
from app.agent.loop import _assistant_message
from app.config import get_settings
from app.services import suggestions

GEMINI = ModelSpec(name="g", base_url="https://generativelanguage.googleapis.com/v1beta/openai/", model="gem", native_tools=True)
GROQ = ModelSpec(name="q", base_url="https://api.groq.com/openai/v1", model="oss", native_tools=True)
SIG = {"google": {"thought_signature": "abc123"}}
SENTINEL = providers.SKIP_THOUGHT_SIGNATURE


@pytest.fixture(autouse=True)
def _reset_transport():
    yield
    providers.transport = None


def _capture(response_json=None, status=200, text=None):
    sent = []

    def handler(request):
        sent.append(json.loads(request.content))
        if text is not None:
            return httpx.Response(status, text=text)
        return httpx.Response(status, json=response_json)
    providers.transport = httpx.MockTransport(handler)
    return sent


def _assistant_with(extra=None):
    call = {"id": "c1", "name": "view_cart", "arguments": {}}
    if extra:
        call["extra_content"] = extra
    return [{"role": "user", "content": "hi"}, _assistant_message("", [call]),
            {"role": "tool", "tool_call_id": "c1", "content": "{}"}]


def test_gemini_signature_round_trips_non_streamed():
    async def run():
        reply = {"choices": [{"message": {"content": None, "tool_calls": [
            {"id": "c1", "type": "function", "function": {"name": "view_cart", "arguments": "{}"}, "extra_content": SIG}]}}]}
        _capture(reply)
        result = await providers.chat_once(GEMINI, [{"role": "user", "content": "x"}])
        assert result.tool_calls[0]["extra_content"] == SIG
        sent = _capture({"choices": [{"message": {"content": "ok"}}]})
        await providers.chat_once(GEMINI, _assistant_with(result.tool_calls[0]["extra_content"]))
        assert sent[0]["messages"][1]["tool_calls"][0]["extra_content"] == SIG
    asyncio.run(run())


def test_gemini_signature_captured_from_streamed_first_delta():
    async def run():
        chunks = [
            {"choices": [{"delta": {"tool_calls": [{"index": 0, "id": "c1", "extra_content": SIG,
                                                    "function": {"name": "view_cart", "arguments": ""}}]}}]},
            {"choices": [{"delta": {"tool_calls": [{"index": 0, "function": {"arguments": "{}"}}]}}]},
        ]
        _capture(text="".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n")
        final = [i async for i in providers.chat_stream(GEMINI, [{"role": "user", "content": "x"}])][-1]
        assert final.tool_calls[0]["extra_content"] == SIG
    asyncio.run(run())


def test_fallback_to_gemini_injects_sentinel():
    async def run():
        sent = _capture({"choices": [{"message": {"content": "ok"}}]})
        await providers.chat_once(GEMINI, _assistant_with())
        assert sent[0]["messages"][1]["tool_calls"][0]["extra_content"] == SENTINEL
    asyncio.run(run())


def test_groq_request_never_contains_extra_content():
    async def run():
        sent = _capture({"choices": [{"message": {"content": "ok"}}]})
        await providers.chat_once(GROQ, _assistant_with(SIG))
        assert "extra_content" not in json.dumps(sent[0])
    asyncio.run(run())


def test_wait_time_parsing():
    assert providers._wait_seconds("Please try again in 7m12.5s.") == 432.5
    assert providers._wait_seconds("try again in 1h2m3s") == 3723
    assert providers._wait_seconds("Please try again in 850ms") is None
    assert providers._wait_seconds("no hint") is None


def _groq_429(message, **kw):
    return httpx.Response(429, text=json.dumps({"error": {"message": message}}), **kw)


def test_daily_limits_are_quota_with_wait_from_message():
    for words in ("requests per day (RPD)", "tokens per day (TPD)"):
        with pytest.raises(providers.ProviderError) as e:
            providers._raise_for_status(_groq_429(f"on {words}: Limit 100. Please try again in 14m24s."), "x " + words + " try again in 14m24s")
        assert e.value.kind == "quota" and e.value.retry_after == 864
    with pytest.raises(providers.ProviderError) as e:
        providers._raise_for_status(_groq_429("on requests per day (RPD): Limit 100"), "requests per day (RPD): Limit 100")
    assert e.value.kind == "quota" and e.value.retry_after is None  # router then cools down for 1 hour


def test_per_minute_limit_uses_message_wait_in_seconds():
    text = "on tokens per minute (TPM): Limit 8000. Please try again in 6.5s."
    with pytest.raises(providers.ProviderError) as e:
        providers._raise_for_status(_groq_429(text), text)
    assert e.value.kind == "rate_limit" and e.value.retry_after == 6.5


def _weather_transport(payload=None, fail=False):
    def handler(request):
        if fail:
            raise httpx.ConnectError("blocked")
        return httpx.Response(200, json=payload)
    return httpx.MockTransport(handler)


def _patch_http(monkeypatch, transport):
    real = httpx.get
    monkeypatch.setattr(suggestions.httpx, "get", lambda url, **kw: httpx.Client(transport=transport).get(url, **kw))
    return real


@pytest.fixture
def weather_on(monkeypatch):
    monkeypatch.setattr(get_settings(), "weather_enabled", True)
    suggestions._weather_cache.clear()
    suggestions._last_warned.clear()


def test_weather_used_in_headline_and_context_answer(monkeypatch, weather_on):
    payload = {"current": {"temperature_2m": 16.4, "precipitation": 0.0, "weather_code": 1}}
    _patch_http(monkeypatch, _weather_transport(payload))
    assert "16°C and cold in Bengaluru" in suggestions.suggestions_for("Bengaluru")["headline"]
    assert "16°C" in suggestions.context_answer("Bengaluru")["text"]


def test_weather_failure_warns_once(monkeypatch, weather_on, caplog):
    _patch_http(monkeypatch, _weather_transport(fail=True))
    with caplog.at_level(logging.WARNING, logger=suggestions.log.name):
        assert suggestions.fetch_weather("Pune") is None
        suggestions._weather_cache.clear()
        assert suggestions.fetch_weather("Pune") is None
    warnings = [r for r in caplog.records if "weather lookup failed for Pune" in r.getMessage()]
    assert len(warnings) == 1 and "ConnectError" in warnings[0].getMessage()
