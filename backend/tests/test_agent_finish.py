"""End-of-turn guarantees: a cart change always ends with a preview, and an unsafe requested dish is explained."""
from app.agent.declines import decline_note
from app.agent.mcp_client import ToolResult
from tests.test_agent_guards import PARATHA, FakeMCP, ScriptedModel, make_ctx, run

PREVIEW = {"confirmation_id": "c1", "warnings": [], "total": 90, "over_budget_by": 0, "summary": "Aloo Paratha x1, Rs 90."}


class PreviewMCP(FakeMCP):
    def __init__(self, preview_error=None, hidden=None):
        super().__init__()
        self.preview_error, self.hidden = preview_error, hidden

    async def call(self, name, args=None, timeout=30):
        if name == "preview_order":
            self.calls.append((name, args or {}))
            if self.preview_error:
                return ToolResult(False, error={"code": "CART_EMPTY", "message": self.preview_error, "details": {}, "hint": ""})
            return ToolResult(True, {"preview": PREVIEW})
        if name == "search_restaurants" and self.hidden:
            self.calls.append((name, args or {}))
            return ToolResult(True, {"restaurants": [{"id": "R1", "name": "R", "dishes": [PARATHA]}], **self.hidden})
        return await super().call(name, args, timeout)


SEARCH_AND_ADD = [[("search_restaurants", {"query": "aloo paratha"})], [("add_to_cart", {"dish_id": "D0200", "quantity": 1})]]


def names(events, kind):
    return [d for n, d in events if n == kind]


def test_cart_change_without_preview_gets_a_preview_from_code():
    mcp = PreviewMCP()
    ctx = make_ctx(ScriptedModel(SEARCH_AND_ADD, final="I've added it to your cart."), mcp, "add aloo paratha")
    events = run(ctx)
    assert ("preview_order", {}) in mcp.calls
    assert names(events, "preview") == [PREVIEW] and ctx.state.value == "PREVIEW_SHOWN" and ctx.last_preview
    assert ctx.final_text == "Aloo Paratha x1, Rs 90. Reply yes to place the order, or tell me what to change."
    assert any(n == "reset" for n, _ in events)  # the model's own text is replaced


def test_model_that_previews_itself_is_not_previewed_twice():
    mcp = PreviewMCP()
    rounds = [*SEARCH_AND_ADD, [("preview_order", {})]]
    run(make_ctx(ScriptedModel(rounds), mcp, "add aloo paratha"))
    assert [c[0] for c in mcp.calls].count("preview_order") == 1


def test_no_forced_preview_after_a_question_or_without_cart_change():
    mcp = PreviewMCP()
    run(make_ctx(ScriptedModel([[("ask_clarification", {"question": "Which one?"})]]), mcp, "something"))
    run(make_ctx(ScriptedModel([[("search_restaurants", {"query": "paratha"})]], final="Here you go."), mcp, "paratha options"))
    assert "preview_order" not in [c[0] for c in mcp.calls]


def test_no_forced_preview_while_a_replace_question_is_pending():
    class Conflict(PreviewMCP):
        async def call(self, name, args=None, timeout=30):
            if name == "add_to_cart":
                err = {"code": "CART_RESTAURANT_CONFLICT", "message": "x", "details": {"new_restaurant": {"name": "R"}}, "hint": ""}
                return ToolResult(False, error=err)
            return await super().call(name, args, timeout)
    mcp = Conflict()
    run(make_ctx(ScriptedModel(SEARCH_AND_ADD, final="Want to replace your cart?"), mcp, "add aloo paratha"))
    assert "preview_order" not in [c[0] for c in mcp.calls]


def test_failed_preview_reports_the_error():
    ctx = make_ctx(ScriptedModel(SEARCH_AND_ADD), PreviewMCP(preview_error="Restaurant closed."), "add aloo paratha")
    run(ctx)
    assert ctx.final_text == "I couldn't build the preview: Restaurant closed." and ctx.last_preview is None


def test_unsafe_requested_dish_is_declined_first():
    hidden = {"hidden_unsafe_count": 2, "hidden_reasons": {"allergen:egg": 2}}
    ctx = make_ctx(ScriptedModel([[("search_restaurants", {"query": "egg fried rice"})]], final="Try the paratha."),
                   PreviewMCP(hidden=hidden), "order egg fried rice")
    events = run(ctx)
    assert ctx.final_text == ("I can't add egg fried rice: the matching dishes contain egg, which you avoid. Try the paratha.")
    assert any(n == "reset" for n, _ in events)


def test_decline_note_rules():
    shown = {"restaurants": [{"dishes": [{"name": "Veg Fried Rice"}]}]}
    both = {**shown, "hidden_reasons": {"allergen:soy": 1, "diet:veg": 2}}
    assert decline_note("chicken fried rice", both, "veg") == (
        "I can't add chicken fried rice: the matching dishes contain soy, which you avoid and do not fit your veg diet.")
    assert decline_note("veg fried rice", both, "veg") is None  # the dish itself is still offered
    assert decline_note("prawn curry", shown, "veg") is None  # nothing hidden for it
