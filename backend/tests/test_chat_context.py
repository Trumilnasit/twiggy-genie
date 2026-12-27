"""Context questions (weather, time, date), the current meal period in replies, widened searches and
group links by restaurant name."""
import asyncio
import os
import time
from datetime import datetime, timezone
import pytest
from sqlalchemy import select
from app.agent import grounding
from app.agent.group_chat import link_target
from app.agent.handler import handle_turn
from app.agent.scope import is_context_question, off_topic_reply, small_talk_reply
from app.agent.state import get_or_create_conversation
from app.models import GroupOrder, Restaurant
from app.services import suggestions
from app.services.suggestions import context_answer, context_for
from tests.conftest import make_user
from tests.test_agent_guards import FakeMCP, ScriptedModel, make_ctx, run
from tests.test_group_chat import CartMCP, turn
from tests.test_group_orders import find_dishes

LUNCH = datetime(2026, 12, 27, 11, 46)  # a Sunday, India time
DINNER = datetime(2026, 12, 27, 21, 0)


@pytest.fixture(autouse=True)
def no_live_weather(monkeypatch):
    monkeypatch.setattr(suggestions, "fetch_weather", lambda city: None)


@pytest.mark.parametrize("text", ["how is the weather in the city?", "is it cold today", "what time is it",
                                  "aaj mausam kaisa hai", "kitna thanda hai", "what's the date today", "which day is it"])
def test_context_questions_are_recognised(text):
    assert is_context_question(text)


@pytest.mark.parametrize("text", ["suggest something for this weather", "I want a hot soup", "order biryani",
                                  "write a poem about rain", "what is the capital of France"])
def test_food_requests_and_other_topics_are_not_context_questions(text):
    assert not is_context_question(text)


def test_context_answer_follows_the_lunch_clock():
    answer = context_answer("Bengaluru", LUNCH)
    assert answer["text"].startswith("It's 11:46 AM on Sunday, 27 Dec in Bengaluru, lunch time. It's winter, so cool and pleasant")
    assert "lunch" in answer["text"] and "dinner" not in answer["text"] and len(answer["prompts"]) == 3
    assert "dinner time" in context_answer("Bengaluru", DINNER)["text"]


def test_clock_is_india_time_whatever_the_server_timezone(monkeypatch):
    monkeypatch.setenv("TZ", "UTC")
    time.tzset()
    try:
        utc_evening = datetime(2026, 12, 27, 6, 16, tzinfo=timezone.utc)  # 11:46 in India
        info = context_for("Bengaluru", utc_evening)
        assert info["period"] == "lunch" and "11:46 AM IST" in info["line"] and "Sunday, 27 December 2026" in info["line"]
        assert context_for("Bengaluru")["now"].utcoffset().total_seconds() == 5.5 * 3600
    finally:
        monkeypatch.undo()
        time.tzset()


def test_templates_use_the_current_meal_period():
    replies = [off_topic_reply(f"write code {i}", "lunch") for i in range(12)]
    assert any("for lunch?" in r for r in replies) and not any("dinner" in r for r in replies)
    assert "lunch" in small_talk_reply("hello", "Asha", "lunch")


def test_chat_answers_a_weather_question_without_a_model(session):
    user = make_user(session, "veg")
    model = ScriptedModel([])
    events = turn(session, user, CartMCP(), model, "how is the weather in the city?")
    reply = "".join(d["text"] for n, d in events if n == "token")
    assert reply.startswith("It's ") and "outside what I can help" not in reply and model.systems == []
    assert any(n == "suggestions" for n, _ in events)


def test_prompt_context_has_weekday_date_time_and_period():
    assert "Sunday, 27 December 2026, 11:46 AM IST" in context_for("Bengaluru", LUNCH)["line"]
    assert "lunch time" in context_for("Bengaluru", LUNCH)["line"]


class EmptyThenFull(FakeMCP):
    """Empty result for a filtered search, restaurants for the widened one."""
    async def call(self, name, args=None, timeout=30):
        result = await super().call(name, args, timeout)
        if name == "search_restaurants" and any(k in (args or {}) for k in ("cuisine", "min_rating", "max_price")):
            result.data["restaurants"] = []
        return result


def test_empty_search_is_retried_once_without_the_model_added_filters():
    mcp = EmptyThenFull()
    model = ScriptedModel([[("search_restaurants", {"min_rating": 4.5, "max_price": 100, "query": "near me"})]])
    run(make_ctx(model, mcp, "which one is good near to me?"))
    searches = [a for n, a in mcp.calls if n == "search_restaurants"]
    assert searches == [{"min_rating": 4.5, "max_price": 100, "query": "near me"}, {}]


def test_widened_search_keeps_a_query_that_names_a_dish_and_tells_the_model():
    mcp = EmptyThenFull()
    model = ScriptedModel([[("search_restaurants", {"query": "paratha", "max_price": 50})]])
    ctx = make_ctx(model, mcp, "paratha under 50")
    events = run(ctx)
    assert [a for n, a in mcp.calls if n == "search_restaurants"][1] == {"query": "paratha"}
    assert sum(1 for n, d in events if n == "trace" and d["tool"] == "search_restaurants") == 2


def test_no_retry_when_there_is_nothing_to_loosen():
    class Empty(FakeMCP):
        async def call(self, name, args=None, timeout=30):
            result = await super().call(name, args, timeout)
            if name == "search_restaurants":
                result.data["restaurants"] = []
            return result
    mcp = Empty()
    run(make_ctx(ScriptedModel([[("search_restaurants", {"query": "paratha"})]]), mcp, "paratha"))
    assert len([1 for n, _ in mcp.calls if n == "search_restaurants"]) == 2  # original + the similar-names lookup, no widening


def test_link_target_reads_the_restaurant_name():
    assert link_target("let's create sharable link for Royal Co 19 chinese restaurant") == "Royal Co 19 chinese"
    assert link_target("share link for Royal Co 19") == "Royal Co 19"
    assert link_target("create a group order link for my friends") is None
    assert link_target("share my cart with friends") is None


@pytest.fixture
def named_restaurant(session):
    rest = session.scalar(select(Restaurant).where(Restaurant.city == "Bengaluru", Restaurant.is_open).order_by(Restaurant.id))
    return rest


def _search_seen(session, deliverable_dishes):
    """seen_dishes as a search listing two deliverable restaurants would leave it."""
    ids = sorted(deliverable_dishes)[:2]
    names = {i: session.get(Restaurant, i).name for i in ids}
    seen = {}
    grounding.remember(seen, "search_restaurants", {"restaurants": [{"id": i, "name": names[i], "dishes": []} for i in ids]})
    return ids, names, seen


def _group_turn(session, host, seen, text):
    async def go():
        conv = get_or_create_conversation(session, host)
        conv.seen_dishes = seen
        return [e async for e in handle_turn(session, conv, host, CartMCP(), ScriptedModel([]), text, None)]
    return asyncio.run(go())


def test_group_link_by_name_of_a_restaurant_seen_in_the_conversation(session, deliverable_dishes):
    ids, names, seen = _search_seen(session, deliverable_dishes)
    host = make_user(session, "veg")
    events = _group_turn(session, host, seen, f"let's create sharable link for {names[ids[0]]} chinese restaurant")
    assert [d["restaurant"] for n, d in events if n == "group"]
    assert session.scalar(select(GroupOrder).where(GroupOrder.host_id == host.id)).restaurant_id == ids[0]


def test_group_link_by_name_falls_back_to_open_restaurants_in_the_city(session, deliverable_dishes):
    rid = sorted(deliverable_dishes)[0]
    host = make_user(session, "veg")
    events = _group_turn(session, host, {}, f"share link for {session.get(Restaurant, rid).name.lower()}")
    assert any(n == "group" for n, _ in events)


def test_model_can_pass_the_second_one(session, deliverable_dishes):
    ids, _, seen = _search_seen(session, deliverable_dishes)
    host = make_user(session, "veg")
    model = ScriptedModel([[("start_group_order", {"restaurant_name": "the second one"})]])
    events = turn_with_seen(session, host, model, seen, "the second one")
    assert [n for n, _ in events if n == "group"]
    assert session.scalar(select(GroupOrder).where(GroupOrder.host_id == host.id)).restaurant_id == ids[1]


def turn_with_seen(session, host, model, seen, text):
    async def go():
        conv = get_or_create_conversation(session, host)
        conv.seen_dishes = seen
        return [e async for e in handle_turn(session, conv, host, CartMCP(), model, text, None)]
    return asyncio.run(go())


def test_unknown_name_asks_one_question_with_nearby_options(session):
    host = make_user(session, "veg")
    events = _group_turn(session, host, {}, "share link for Nonexistent Palace")
    reply = "".join(d["text"] for n, d in events if n == "token")
    assert not any(n == "group" for n, _ in events) and "Did you mean" in reply
    assert session.scalar(select(GroupOrder)) is None
