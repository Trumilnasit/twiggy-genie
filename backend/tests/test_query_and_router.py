import asyncio
from datetime import datetime, timezone
from app.llm import providers
from app.llm.config import ModelSpec
from app.llm.providers import ChatResult, ProviderError
from app.llm.router import AllModelsFailed, LLMRouter
from app.clock import FixedClock
from app.services.catalogue import dish_words, search_restaurants
from tests.conftest import make_user


def test_filler_words_and_numbers_are_dropped():
    assert dish_words("Spicy veg, paneer for 2 please") == ["paneer"]
    assert dish_words("light lunch") == []


def test_filler_only_query_is_no_keyword_filter(session):
    user = make_user(session)
    plain = search_restaurants(session, user)
    assert search_restaurants(session, user, query="spicy veg")["restaurants"] == plain["restaurants"]


def test_any_word_matches_and_more_words_rank_first(session):
    user = make_user(session, diet="nonveg")
    out = search_restaurants(session, user, query="chicken biryani", limit=20, dishes_per_restaurant=10)
    assert out["restaurants"]
    for r in out["restaurants"]:
        counts = [sum(w in d["name"].lower() for w in ("chicken", "biryani")) for d in r["dishes"]]
        assert all(c >= 1 for c in counts) and counts == sorted(counts, reverse=True)


def _spec(name):
    return ModelSpec(name=name, base_url="http://x", model=name, native_tools=True)


def test_all_cooling_down_retries_least_recently_failed(monkeypatch):
    clock = FixedClock(datetime(2026, 1, 1, tzinfo=timezone.utc))
    router = LLMRouter([_spec("a"), _spec("b")], clock=clock)
    calls = []

    async def fake(spec, messages, tools):
        calls.append(spec.name)
        if len(calls) <= 2:
            raise ProviderError("timeout", "slow")
        return ChatResult("ok", [])

    monkeypatch.setattr(providers, "chat_once", fake)
    try:
        asyncio.run(router.chat([]))
    except AllModelsFailed:
        pass
    assert calls == ["a", "b"]
    clock.advance(seconds=1)  # both cooling down; "a" failed first, so it is tried again
    assert asyncio.run(router.chat([])).model_name == "a"
def test_restaurant_name_does_not_pull_in_unrelated_dishes(session):
    user = make_user(session, diet="nonveg", city="Hyderabad")
    out = search_restaurants(session, user, query="biryani", limit=20, dishes_per_restaurant=10)
    assert out["restaurants"]
    assert all("biryani" in d["name"].lower() for r in out["restaurants"] for d in r["dishes"])
def test_full_restaurant_name_still_returns_its_menu(session):
    user = make_user(session, diet="nonveg")
    name = search_restaurants(session, user, limit=1)["restaurants"][0]["name"]
    out = search_restaurants(session, user, query=name, limit=20)
    assert any(r["name"] == name for r in out["restaurants"])


def test_retired_model_is_skipped_for_hours(monkeypatch):
    clock = FixedClock(datetime(2026, 1, 1, tzinfo=timezone.utc))
    router = LLMRouter([_spec("old"), _spec("new")], clock=clock)
    calls = []

    async def fake(spec, messages, tools):
        calls.append(spec.name)
        if spec.name == "old":
            raise ProviderError("model_gone", "HTTP 404 no longer available")
        return ChatResult("ok", [])

    monkeypatch.setattr(providers, "chat_once", fake)
    assert asyncio.run(router.chat([])).failovers == [{"model": "old", "reason": "model_gone"}]
    clock.advance(seconds=3600)
    asyncio.run(router.chat([]))
    assert calls == ["old", "new", "new"]
