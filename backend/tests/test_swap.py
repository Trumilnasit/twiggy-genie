"""Swapping a cart item is done in code: add the new dish, remove the old one, preview (see agent/swap.py)."""
import pytest
from app.agent import swap
from app.agent.loop import PARTWAY, TurnContext, run_turn
from app.agent.mcp_client import ToolResult
from app.agent.state import State
from tests.test_agent_guards import FakeMCP, ScriptedModel, run

def dish(id, name, spice, price=200, rating=4.0, safe=True):
    return {"id": id, "name": name, "spice_level": spice, "price": price, "rating": rating, "safe": safe}
MENU = [dish("D1", "Paneer Tikka Masala", 3), dish("D2", "Paneer Butter Masala", 1, rating=4.5),
        dish("D3", "Veg Korma", 1, rating=4.9), dish("D4", "Paneer Lababdar", 1, rating=4.8, safe=False),
        dish("D5", "Dal Tadka", 2, price=120), dish("D6", "Chilli Paneer", 5)]
LINES = [{"dish_id": "D1", "name": "Paneer Tikka Masala", "quantity": 2}]

class SwapMCP(FakeMCP):
    """Keeps a real little cart so the test can inspect it; `fail` names a call that must fail."""
    def __init__(self, lines=None, fail=None):
        super().__init__()
        self.lines, self.fail = {l["dish_id"]: l["quantity"] for l in (LINES if lines is None else lines)}, fail
    async def call(self, name, args=None, timeout=30):
        if name != "add_to_cart":
            return await super().call(name, args, timeout)
        self.calls.append((name, args))
        removing = args.get("mode") == "set_quantity" and args["quantity"] == 0
        if self.fail == ("remove" if removing and args["dish_id"] == "D1" else "add" if not removing else None):
            return ToolResult(False, error={"code": "X", "message": "Nope.", "details": {}, "hint": ""})
        if removing:
            self.lines.pop(args["dish_id"], None)
        else:
            self.lines[args["dish_id"]] = self.lines.get(args["dish_id"], 0) + args["quantity"]
        return ToolResult(True, {"cart": {"lines": [{"dish_id": d, "name": d, "quantity": q} for d, q in self.lines.items()]}})

def swap_turn(text, mcp=None, lines=None, menu=MENU):
    mcp = mcp or SwapMCP(lines)
    model = ScriptedModel([])
    ctx = TurnContext(model, mcp, {}, {"lines": LINES if lines is None else lines, "restaurant": {"id": "R1"}}, [], text,
                      State.CART_BUILDING)
    request = swap.parse_swap(text)
    assert request is not None
    events = asyncio.run(swap.run_swap(ctx, request, lambda rid: {"dishes": menu}))
    assert model.systems == []  # the model is never called
    return ctx, mcp, events
import asyncio

def test_less_spicy_swap_keeps_quantity_and_the_main_word():
    ctx, mcp, events = swap_turn("swap the paneer for something less spicy")
    assert mcp.lines == {"D2": 2}  # paneer, milder, best rated safe; Veg Korma has no "paneer"; D4 is unsafe
    assert ctx.final_text == ("Swapped Paneer Tikka Masala for Paneer Butter Masala (spice 3 -> 1, Rs 200). "
                              "Preview. Reply yes to place the order, or tell me what to change.")
    assert ctx.state == State.PREVIEW_SHOWN and "preview" in [e[0] for e in events] and "cart" in [e[0] for e in events]

def test_no_milder_dish_leaves_the_cart_unchanged():
    lines = [{"dish_id": "D5", "name": "Dal Tadka", "quantity": 1}]
    ctx, mcp, _ = swap_turn("replace the dal with something milder", lines=lines, menu=[MENU[4], MENU[5]])
    assert mcp.lines == {"D5": 1} and "add_to_cart" not in [c[0] for c in mcp.calls]
    assert ctx.final_text.startswith("I couldn't find a milder dish than Dal Tadka")

def test_item_not_in_cart_asks_one_question_naming_the_cart():
    ctx, mcp, _ = swap_turn("swap the biryani for something cheaper")
    assert ctx.final_text == "Which item do you want to swap: Paneer Tikka Masala?" and mcp.lines == {"D1": 2}

def test_hinglish_and_named_dish_and_vague_item():
    assert swap_turn("paneer ki jagah kam teekha kuch do")[1].lines == {"D2": 2}
    assert swap_turn("change it to dal tadka")[1].lines == {"D5": 2}
    assert swap_turn("instead of the paneer give me something cheaper")[1].lines == {"D5": 2}

def test_spicier_modifier():
    assert swap_turn("swap paneer with something spicier")[1].lines == {"D6": 2}

def test_failed_removal_rolls_back_the_new_dish():
    ctx, mcp, _ = swap_turn("swap paneer for something less spicy", SwapMCP(fail="remove"))
    assert mcp.lines == {"D1": 2} and ctx.final_text == "I couldn't remove Paneer Tikka Masala, so I left your cart unchanged."

def test_failed_add_changes_nothing():
    ctx, mcp, _ = swap_turn("swap paneer for something less spicy", SwapMCP(fail="add"))
    assert mcp.lines == {"D1": 2} and ctx.final_text.endswith("Your cart is unchanged.")

@pytest.mark.parametrize("text", ["make it two", "change my address to Indiranagar", "change it to 2", "swap",
                                  "add paneer instead", "order paneer for two"])
def test_other_messages_are_not_swaps(text):
    assert swap.parse_swap(text) is None

class DownRouter:
    async def chat_stream(self, *a, **k):
        from app.llm.router import AllModelsFailed
        raise AllModelsFailed([])
        yield

def test_failure_wording_depends_on_whether_the_cart_changed():
    def failed(touched):
        ctx = TurnContext(DownRouter(), FakeMCP(), {}, {}, [], "hello there", State.BROWSING, cart_touched=touched)
        run(ctx)
        return ctx.final_text
    assert failed(True) == PARTWAY
    assert "I haven't changed your cart" in failed(False)
