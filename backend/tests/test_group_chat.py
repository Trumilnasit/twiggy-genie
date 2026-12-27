"""Starting a group order from the Genie chat: model tool, code shortcut, and the MCP server staying at eight tools."""
import asyncio
import pytest
from sqlalchemy import select
from app.agent.group_chat import wants_group_order
from app.agent.handler import handle_turn
from app.agent.state import get_or_create_conversation
from app.api.mcp_server import mcp
from app.models import GroupOrder
from app.services.cart import add_to_cart
from tests.conftest import make_user
from tests.test_agent_guards import FakeMCP, ScriptedModel
from tests.test_group_orders import find_dishes
class CartMCP(FakeMCP):
    """FakeMCP whose cart holds a dish of the given restaurant (or nothing)."""
    def __init__(self, restaurant=None):
        super().__init__()
        self.restaurant = restaurant
    async def call(self, name, args=None, timeout=30):
        result = await super().call(name, args, timeout)
        if name == "view_cart" and self.restaurant:
            result.data["cart"] = {"restaurant": self.restaurant, "lines": []}
        return result
def turn(session, user, mcp_, model, text):
    async def go():
        conv = get_or_create_conversation(session, user)
        return [e async for e in handle_turn(session, conv, user, mcp_, model, text, None)]
    return asyncio.run(go())
@pytest.fixture
def host_with_cart(session, deliverable_dishes):
    rid, _, veg, _, _ = find_dishes(deliverable_dishes)
    host = make_user(session, "veg")
    add_to_cart(session, host, [{"dish_id": veg.id, "quantity": 1}])
    return host, rid
def group_events(events):
    return [data for name, data in events if name == "group"]
def test_model_tool_starts_a_group_for_the_carts_restaurant(session, host_with_cart):
    host, rid = host_with_cart
    model = ScriptedModel([[("start_group_order", {})]])
    events = turn(session, host, CartMCP(), model, "I want to order along with my gang")
    (payload,) = group_events(events)
    group = session.scalar(select(GroupOrder).where(GroupOrder.host_id == host.id))
    assert payload["group_id"] == group.id and group.restaurant_id == rid
    assert payload["share_url"].endswith(f"/join/{group.invite_code}") and payload["share_path"] == f"/join/{group.invite_code}"
    reply = "".join(d["text"] for n, d in events if n == "token")
    assert reply.startswith("Here's your group order link for ") and "You'll check out once for everyone." in reply
    assert len(model.systems) == 1  # the reply is a template, no second model round


def test_model_may_name_a_restaurant_it_has_seen(session, deliverable_dishes):
    rid, _, veg, _, _ = find_dishes(deliverable_dishes)
    host = make_user(session, "veg")
    model = ScriptedModel([[("start_group_order", {"restaurant_id": rid})]])
    events = asyncio.run(_collect(session, host, model, {veg.id: veg.name}))
    assert group_events(events)[0]["restaurant"]


def test_unseen_restaurant_id_is_refused(session, deliverable_dishes):
    rid, *_ = find_dishes(deliverable_dishes)
    host = make_user(session, "veg")
    events = asyncio.run(_collect(session, host, ScriptedModel([[("start_group_order", {"restaurant_id": rid})]]), {}))
    assert group_events(events) == []
    assert session.scalar(select(GroupOrder)) is None


async def _collect(session, host, model, seen):
    from app.agent.loop import TurnContext, run_turn
    from app.agent.group_chat import start_for_chat
    from app.agent.state import State
    ctx = TurnContext(model, CartMCP(), {"diet": "veg", "allergens": [], "city": "Bengaluru"}, {}, [], "group order at that place",
                      State.BROWSING, seen_dishes=dict(seen),
                      group_starter=lambda r, n=None: start_for_chat(session, host, r, ctx.seen_dishes, n))
    return [e async for e in run_turn(ctx)]


def test_no_cart_and_no_restaurant_gives_an_error_and_one_question(session):
    host = make_user(session, "veg")
    model = ScriptedModel([[("start_group_order", {})], [("ask_clarification", {"question": "Which restaurant should the group order from?"})]])
    events = turn(session, host, CartMCP(), model, "office order with colleagues")
    assert group_events(events) == [] and session.scalar(select(GroupOrder)) is None
    traces = [d for n, d in events if n == "trace"]
    assert traces[0]["tool"] == "start_group_order" and not traces[0]["ok"]
    assert "".join(d["text"] for n, d in events if n == "token").strip() == "Which restaurant should the group order from?"


@pytest.mark.parametrize("text", ["share my cart with friends", "dosto ke saath order karna hai", "start a group order",
                                  "office order with colleagues", "Order with friends", "cart share karo doston ke saath"])
def test_shortcut_phrases_match(text):
    assert wants_group_order(text)


@pytest.mark.parametrize("text", ["veg biryani under 300", "send my order faster", "add paneer", "order with extra cheese"])
def test_ordinary_requests_do_not_match(text):
    assert not wants_group_order(text)


def test_shortcut_starts_the_group_without_calling_the_model(session, host_with_cart):
    host, rid = host_with_cart
    model = ScriptedModel([])
    events = turn(session, host, CartMCP({"id": rid, "name": "R"}), model, "share my cart with friends")
    assert len(group_events(events)) == 1 and model.systems == []
    assert session.scalar(select(GroupOrder).where(GroupOrder.host_id == host.id)).restaurant_id == rid


def test_mcp_server_still_has_exactly_the_eight_tools():
    names = {t.name for t in asyncio.run(mcp.list_tools())}
    assert names == {"search_restaurants", "get_menu", "add_to_cart", "view_cart", "preview_order", "place_order",
                     "track_order", "cancel_order"}


def test_headline_names_the_live_condition_or_falls_back_to_the_season(monkeypatch):
    from datetime import datetime
    from app.services import suggestions
    now = datetime(2026, 12, 26, 22, 34)
    monkeypatch.setattr(suggestions, "fetch_weather", lambda city: {"temperature_c": 17, "condition": "cold"})
    live = suggestions.suggestions_for("Bengaluru", now)
    assert live["headline"] == "17°C and cold in Bengaluru right now - how about something warm?"
    assert live["weather"] == {"temperature_c": 17, "condition": "cold"} and len(live["prompts"]) == 3
    monkeypatch.setattr(suggestions, "fetch_weather", lambda city: None)
    assert suggestions.suggestions_for("Bengaluru", now)["headline"] == "It's winter season in Bengaluru - how about something warm?"
