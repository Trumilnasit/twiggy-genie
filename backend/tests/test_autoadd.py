"""Explicit order requests end with a cart and preview even when the model only searched (see agent/autoadd.py)."""
from app.agent.autoadd import is_explicit_order, quantity
from app.agent.loop import first_question
from app.agent.mcp_client import ToolResult
from tests.test_agent_guards import FakeMCP, ScriptedModel, make_ctx, run

BIRYANI = {"id": "D1", "name": "Paneer Biryani", "price": 200, "eta_minutes": 25, "spice_level": 4}
MILD = {"id": "D2", "name": "Curd Rice", "price": 100, "eta_minutes": 20, "spice_level": 1}
RESTAURANT = {"id": "R1", "name": "Spice Hub", "cuisine": "Biryani", "dishes": [MILD, BIRYANI]}


class OrderMCP(FakeMCP):
    def __init__(self, conflict=False):
        super().__init__()
        self.conflict = conflict

    async def call(self, name, args=None, timeout=30):
        if name == "search_restaurants":
            self.calls.append((name, args or {}))
            return ToolResult(True, {"restaurants": [RESTAURANT]})
        if name == "add_to_cart" and self.conflict:
            self.calls.append((name, args or {}))
            err = {"code": "CART_RESTAURANT_CONFLICT", "message": "x", "details": {"new_restaurant": {"name": "Spice Hub"}}, "hint": ""}
            return ToolResult(False, error=err)
        if name == "add_to_cart":
            self.calls.append((name, args or {}))
            return ToolResult(True, {"cart": {"lines": [{"dish_id": args["dish_id"], "name": "x", "quantity": args["quantity"]}]}})
        return await super().call(name, args, timeout)


def order(text, query, mcp=None, final="Here are some options."):
    mcp = mcp or OrderMCP()
    ctx = make_ctx(ScriptedModel([[("search_restaurants", {"query": query})]], final=final), mcp, text)
    run(ctx)
    return ctx, mcp


def test_spicy_request_under_budget_adds_the_spicy_dish():
    ctx, mcp = order("order something spicy under Rs 300 that arrives in 30 minutes", "spicy")
    assert ("add_to_cart", {"dish_id": "D1", "quantity": 1}) in mcp.calls
    assert ctx.final_text == ("I picked Paneer Biryani from Spice Hub (Biryani) for you. "
                              "Preview. Reply yes to place the order, or tell me what to change.")


def test_ten_biryanis_for_the_office_adds_ten():
    ctx, mcp = order("order 10 paneer biryanis for the office", "paneer biryani")
    assert ("add_to_cart", {"dish_id": "D1", "quantity": 10}) in mcp.calls
    assert ctx.state.value == "PREVIEW_SHOWN"


def test_questions_are_never_auto_added():
    for text in ("which biryani do you suggest?", "show me paneer biryani options", "what spicy dishes are there"):
        ctx, mcp = order(text, "paneer biryani")
        assert "add_to_cart" not in [c[0] for c in mcp.calls] and ctx.final_text == "Here are some options."


def test_budget_that_nothing_fits_adds_nothing():
    _, mcp = order("order paneer biryani under Rs 150", "paneer biryani")
    assert "add_to_cart" not in [c[0] for c in mcp.calls]


def test_cart_conflict_asks_the_replace_question():
    ctx, mcp = order("order paneer biryani", "paneer biryani", OrderMCP(conflict=True))
    assert ctx.pending_action["type"] == "replace" and "preview_order" not in [c[0] for c in mcp.calls]
    assert ctx.final_text.startswith("Your cart has items from another restaurant. Replace it with Paneer Biryani")


def test_quantity_and_order_detection():
    assert quantity("order biryani for two under Rs 500") == 2 and quantity("khila do") == 1
    assert quantity("order something in 30 minutes") == 1 and quantity("do biryani chahiye") == 2
    assert is_explicit_order("mujhe biryani chahiye") and not is_explicit_order("what is good here?")


def test_only_the_first_question_is_kept():
    assert first_question("Got it. Which city? And what budget?") == "Which city?"
    assert first_question("What would you like?") == "What would you like?"
    ctx = make_ctx(ScriptedModel([[("ask_clarification", {"question": "Veg or non-veg? And how spicy?"})]]), OrderMCP(), "something")
    run(ctx)
    assert ctx.final_text == "Veg or non-veg?"
    ctx = make_ctx(ScriptedModel([], final="Which one do you want? Also, how many?"), OrderMCP(), "hi there")
    run(ctx)
    assert ctx.final_text == "Which one do you want?"
HEADLINE = "order something spicy under 300 that arrives in 30 minutes, no peanuts, I'm vegetarian"
SLOW = {"id": "D3", "name": "Mirchi Curry", "price": 250, "eta_minutes": 42, "spice_level": 3}
SLOWER = {"id": "D4", "name": "Hot Thali", "price": 280, "eta_minutes": 55, "spice_level": 4}
class ForcedMCP(OrderMCP):
    """Search honours max_eta_minutes, min_spice and max_price the way the server does."""
    def __init__(self, dishes):
        super().__init__()
        self.dishes = dishes
    async def call(self, name, args=None, timeout=30):
        if name != "search_restaurants":
            return await super().call(name, args, timeout)
        args = args or {}
        self.calls.append((name, args))
        fits = [d for d in self.dishes if d["price"] <= args.get("max_price", 10**6) and d["spice_level"] >= args.get("min_spice", 0)
                and d["eta_minutes"] <= args.get("max_eta_minutes", 10**6)]
        return ToolResult(True, {"restaurants": [{**RESTAURANT, "dishes": fits}] if fits else []})
def ask_only(text, mcp, profile=None):
    ctx = make_ctx(ScriptedModel([[("ask_clarification", {"question": "Which spicy vegetarian dish would you like to order?"})]]), mcp, text)
    ctx.profile = {**ctx.profile, **(profile or {"diet": "veg", "allergens": ["peanut"]})}
    run(ctx)
    return ctx
def test_model_that_only_asks_is_overruled_for_an_actionable_request():
    mcp = ForcedMCP([MILD, BIRYANI, SLOW])
    ctx = ask_only(HEADLINE, mcp)
    search = next(a for n, a in mcp.calls if n == "search_restaurants")
    assert search["min_spice"] == 3 and search["max_price"] == 300 and search["max_eta_minutes"] == 30
    assert search["veg_only"] and search["avoid_allergens"] == ["peanut"]
    assert ("add_to_cart", {"dish_id": "D1", "quantity": 1}) in mcp.calls and ctx.state.value == "PREVIEW_SHOWN"
    assert ctx.final_text.startswith("I picked Paneer Biryani from Spice Hub (Biryani) for you. Preview.")
def test_unmet_eta_is_widened_and_the_fastest_eta_is_reported():
    mcp = ForcedMCP([SLOWER, SLOW, MILD])
    ctx = ask_only(HEADLINE, mcp)
    assert ("add_to_cart", {"dish_id": "D3", "quantity": 1}) in mcp.calls
    assert "the fastest option arrives in about 42 minutes" in ctx.final_text
    assert all(a.get("max_price") == 300 and a.get("avoid_allergens") == ["peanut"] for n, a in mcp.calls if n == "search_restaurants")
def test_vague_request_still_gets_the_single_question():
    mcp = ForcedMCP([MILD, BIRYANI])
    ctx = ask_only("order something nice", mcp)
    assert "search_restaurants" not in [c[0] for c in mcp.calls] and ctx.final_text.endswith("?")
