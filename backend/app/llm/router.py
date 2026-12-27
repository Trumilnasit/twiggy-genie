"""Priority-order failover over the configured model chain. State is in memory (resets on restart)."""
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import AsyncIterator, Callable

from app.clock import Clock, get_clock
from app.llm import providers
from app.llm.config import ModelSpec, available
from app.llm.providers import ChatResult, ProviderError

QUOTA_COOLDOWN_S = 3600
MODEL_GONE_COOLDOWN_S = 6 * 3600  # a retired model id will not come back, so do not retry it every turn
DEFAULT_COOLDOWN_S = 60


class AllModelsFailed(Exception):
    def __init__(self, failovers: list[dict]):
        super().__init__("all models failed")
        self.failovers = failovers


@dataclass
class RouterResult:
    result: ChatResult
    model_name: str
    failovers: list[dict] = field(default_factory=list)  # [{model, reason}] for models tried before the answer


@dataclass
class _State:
    cooldown_until: datetime | None = None
    failed_at: datetime | None = None
    last_error: str | None = None
    calls_day: str = ""
    calls_today: int = 0


class LLMRouter:
    def __init__(self, models: list[ModelSpec], clock: Clock | None = None,
                 call_logger: Callable[[dict], None] | None = None):
        self.models = models
        self.clock = clock or get_clock()
        self.call_logger = call_logger
        self.state = {m.name: _State() for m in models}

    def _usable(self) -> list[ModelSpec]:
        """Models with their key present and not cooling down, in priority order (see the fallback below)."""
        now = self.clock.now()
        usable = [m for m in self.models if available(m)
                  and not ((until := self.state[m.name].cooldown_until) and until > now)]
        if usable:
            return usable
        # Everything is cooling down: try the model that failed longest ago instead of failing at once.
        cooling = [m for m in self.models if available(m)]
        return [min(cooling, key=lambda m: self.state[m.name].failed_at or now)] if cooling else []

    def _count_call(self, spec: ModelSpec) -> None:
        state, today = self.state[spec.name], self.clock.now().date().isoformat()
        if state.calls_day != today:
            state.calls_day, state.calls_today = today, 0
        state.calls_today += 1

    def _log(self, spec: ModelSpec, outcome: str, result: ChatResult | None = None, latency_ms: int = 0) -> None:
        if not self.call_logger:
            return
        tin, tout = (result.input_tokens, result.output_tokens) if result else (0, 0)
        self.call_logger({
            "model_name": spec.name, "input_tokens": tin, "output_tokens": tout,
            "latency_ms": result.latency_ms if result else latency_ms, "outcome": outcome,
            "price": (tin * spec.price_input_per_mtok + tout * spec.price_output_per_mtok) / 1_000_000,
        })

    def _cool_down(self, spec: ModelSpec, err: ProviderError) -> None:
        if err.retry_after:
            seconds = err.retry_after
        elif err.kind == "model_gone":
            seconds = MODEL_GONE_COOLDOWN_S
        elif err.kind == "quota":
            seconds = QUOTA_COOLDOWN_S
        else:
            seconds = DEFAULT_COOLDOWN_S
        state = self.state[spec.name]
        state.failed_at = self.clock.now()
        state.cooldown_until = state.failed_at + timedelta(seconds=seconds)
        state.last_error = str(err)

    def _fail(self, spec: ModelSpec, err: ProviderError, failovers: list[dict]) -> None:
        self._log(spec, err.kind)
        # A malformed tool call is a problem with this request, not with the provider: no cooldown.
        if err.kind == "invalid_tool_call":
            self.state[spec.name].last_error = str(err)
        else:
            self._cool_down(spec, err)
        failovers.append({"model": spec.name, "reason": err.kind})

    async def chat(self, messages: list[dict], tools: list[dict] | None = None,
                   validate_tools: Callable[[list[dict]], str | None] | None = None) -> RouterResult:
        failovers: list[dict] = []
        for spec in self._usable():
            history = messages
            for attempt in (1, 2):  # attempt 2 is the single repair retry
                self._count_call(spec)
                try:
                    result = await providers.chat_once(spec, history, tools)
                    problem = validate_tools(result.tool_calls) if validate_tools and result.tool_calls else None
                    if problem:
                        raise ProviderError("invalid_tool_call", problem)
                except ProviderError as err:
                    if err.kind == "invalid_tool_call" and attempt == 1:
                        self._log(spec, err.kind)
                        history = messages + [{"role": "user", "content":
                                               f"Your last tool call was invalid: {err}. Call the tool again with valid arguments."}]
                        continue
                    self._fail(spec, err, failovers)
                    break
                self._log(spec, "ok", result)
                return RouterResult(result, spec.name, failovers)
        raise AllModelsFailed(failovers)

    async def chat_stream(self, messages: list[dict], tools: list[dict] | None = None,
                          validate_tools: Callable[[list[dict]], str | None] | None = None
                          ) -> AsyncIterator[tuple[str, object]]:
        """Yields ("token", text), ("tool_start", {}), ("reset", {}) when what was streamed is discarded
        (failed stream or invalid tool call), and finally ("done", RouterResult).
        Failover and the one repair retry work as in `chat`; validation runs once the stream is complete."""
        failovers: list[dict] = []
        for spec in self._usable():
            history = messages
            for attempt in (1, 2):
                self._count_call(spec)
                streamed = False
                try:
                    async for item in providers.chat_stream(spec, history, tools):
                        if isinstance(item, ChatResult):
                            problem = validate_tools(item.tool_calls) if validate_tools and item.tool_calls else None
                            if problem:
                                raise ProviderError("invalid_tool_call", problem)
                            self._log(spec, "ok", item)
                            yield "done", RouterResult(item, spec.name, failovers)
                            return
                        streamed = True
                        yield ("tool_start", {}) if item is providers.TOOL_START else ("token", item)
                except ProviderError as err:
                    if streamed:
                        yield "reset", {}
                    if err.kind == "invalid_tool_call" and attempt == 1:
                        self._log(spec, err.kind)
                        history = messages + [{"role": "user", "content":
                                               f"Your last tool call was invalid: {err}. Call the tool again with valid arguments."}]
                        continue
                    self._fail(spec, err, failovers)
                    break
        raise AllModelsFailed(failovers)
    def status(self) -> list[dict]:
        now = self.clock.now()
        return [{
            "name": m.name,
            "available": available(m),
            "cooling_until": s.cooldown_until.isoformat() if s.cooldown_until and s.cooldown_until > now else None,
            "last_error": s.last_error,
            "calls_today": s.calls_today,
        } for m in self.models for s in [self.state[m.name]]]
