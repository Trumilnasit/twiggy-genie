"""Live bug: "spicy, no peanuts" reached the search as a dish query and ended in "I can't add peanut"."""
import pytest
from app.agent.declines import clean_search_args, decline_note
from app.agent.mcp_client import ToolResult
from app.agent.prompts import build_system_prompt, language_line
from tests.test_agent_guards import FakeMCP, ScriptedModel, make_ctx, run

PEANUT_CURRY = {"id": "D9", "name": "Peanut Masala", "price": 150, "eta_minutes": 20, "spice_level": 5, "allergens": ["peanut"]}
SAFE = {"id": "D1", "name": "Kadai Paneer", "price": 250, "eta_minutes": 20, "spice_level": 5, "allergens": ["dairy"]}
PRICEY = {"id": "D2", "name": "Spicy Thali", "price": 450, "eta_minutes": 20, "spice_level": 5, "allergens": []}
RESTAURANT = {"id": "R1", "name": "Spice Hub", "cuisine": "North Indian", "dishes": [PRICEY, SAFE]}


class LiveMCP(FakeMCP):
    """Like the live server: a query that is an allergen word matches only hidden dishes."""
    async def call(self, name, args=None, timeout=30):
        args = args or {}
        if name == "search_restaurants":
            self.calls.append((name, args))
            if "peanut" in (args.get("query") or ""):
                return ToolResult(True, {"restaurants": [], "hidden_reasons": {"allergen:peanut": 3}})
            return ToolResult(True, {"restaurants": [RESTAURANT], "hidden_reasons": {"allergen:peanut": 3}})
        if name == "add_to_cart":
            self.calls.append((name, args))
            return ToolResult(True, {"cart": {"lines": [{"dish_id": args["dish_id"], "name": "x", "quantity": args["quantity"]}]}})
        return await super().call(name, args, timeout)


@pytest.mark.parametrize("query", ["spicy no peanuts", "peanuts"])
def test_live_call_adds_a_safe_dish_and_previews(query):
    mcp = LiveMCP()
    call = {"query": query, "min_spice": 3, "max_price": 300}
    ctx = make_ctx(ScriptedModel([[("search_restaurants", call)]]), mcp, "order something spicy under 300, no peanuts")
    run(ctx)
    search = next(a for n, a in mcp.calls if n == "search_restaurants")
    assert "peanut" not in search.get("query", "") and search["avoid_allergens"] == ["peanut"]
    added = [a for n, a in mcp.calls if n == "add_to_cart"]
    assert added == [{"dish_id": "D1", "quantity": 1}]
    assert SAFE["price"] * added[0]["quantity"] <= 300 and "peanut" not in SAFE["allergens"]
    assert ctx.previewed and ctx.state.value == "PREVIEW_SHOWN"
    assert not ctx.final_text.startswith("I can't add peanut") and not ctx.declines


def test_query_cleaning_keeps_real_dish_names():
    assert clean_search_args({"query": "egg fried rice"}) == {"query": "egg fried rice"}
    assert clean_search_args({"query": "paneer without peanuts", "avoid_allergens": ["soy"]}) == {
        "query": "paneer", "avoid_allergens": ["peanut", "soy"]}
    assert clean_search_args({"query": "no eggs, no prawns"}) == {"avoid_allergens": ["egg", "shellfish"]}
    assert clean_search_args({"max_price": 100}) == {"max_price": 100}


def test_decline_never_names_an_allergen_or_negation():
    data = {"restaurants": [], "hidden_reasons": {"allergen:peanut": 2}}
    assert decline_note("peanuts", data, "veg") is None and decline_note("no peanuts", data, "veg") is None
    assert decline_note("prawn curry", {"restaurants": [], "hidden_reasons": {"allergen:shellfish": 1}}, "veg") == \
        "I can't add prawn curry: the matching dishes contain shellfish, which you avoid."


def test_language_line_follows_the_message():
    for text in ("mujhe kuch teekha chahiye", "biryani kar do", "300 ke andar kuch dikhao bhai", "Paneer hai kya"):
        assert language_line(text) == "Reply in Hinglish."
    for text in ("order something spicy under 300, no peanuts", "show me biryani", ""):
        assert language_line(text) == "Reply in English."


def test_system_prompt_carries_the_language_line():
    profile = {"diet": "veg", "allergens": [], "city": "Bengaluru"}
    assert "Reply in Hinglish." in build_system_prompt(profile, {}, "BROWSING", user_text="mujhe khana chahiye")
    assert "Reply in English." in build_system_prompt(profile, {}, "BROWSING", user_text="I want food")
