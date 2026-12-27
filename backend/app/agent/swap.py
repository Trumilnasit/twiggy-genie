"""Swapping a cart item ("swap the paneer for something less spicy") is done in code, not by the model.
Models tend to add the new dish and forget to remove the old one. Here code picks the replacement from the same
restaurant's menu (safe dishes only), adds it, removes the old line, and rolls back if the removal fails.
Every change still goes through the MCP tools, so each guardrail of add_to_cart applies unchanged.
"""
import re
from dataclasses import dataclass
from typing import Callable
from app.agent import grounding, loop
from app.agent.loop import Event, TurnContext

# "swap X for Y", "replace X with Y", "change X to Y", "instead of X give me Y", "X ki jagah Y", "X hata ke Y".
PATTERNS = [re.compile(p, re.I) for p in (
    r"\b(?:swap|replace|change|exchange)\s+(?P<x>.+?)\s+(?:for|with|by|to|into)\s+(?P<y>.+)",
    r"\binstead\s+of\s+(?P<x>.+?)(?:\s*,\s*|\s+(?:give|get|send|bring|add|i\s+want|i'd\s+like|can\s+i\s+have|have)\s+)(?P<y>.+)",
    r"(?P<x>.+?)\s+ki\s+jagah\s+(?P<y>.+)",
    r"(?P<x>.+?)\s+hata\s*(?:ke|kar|do)?\s+(?P<y>.+)")]
# "change my address to ..." and "change quantity to 2" are not swaps.
NOT_A_DISH_EDIT = re.compile(r"\b(address|location|city|diet|budget|allergen|allergy|profile|delivery|quantity|qty|name|password)\b", re.I)
MODIFIERS = {  # modifier -> phrases (English and Hinglish), checked in this order
    "milder": r"\b(?:less|kam|thoda\s+kam|lighter|not\s+so)\s+(?:spicy|spice|teekha|teekhi|mirch\w*)\b|\bmild(?:er)?\b",
    "spicier": r"\bspicier\b|\bhotter\b|\b(?:more|zyada|jyada|extra)\s+(?:spicy|spice|teekha|teekhi)\b",
    "cheaper": r"\bcheaper\b|\bcheap\b|\bsast[aei]\b|\bless\s+expensive\b|\bkam\s+(?:price|daam|dam)\b"}
VAGUE_ITEM = frozenset("it this that one dish item isko ise usko yeh ye woh wo".split())
ARTICLES = frozenset("the a an my me".split())
NOT_NAME = grounding.GENERIC_WORDS | ARTICLES | frozenset("regular special combo large small".split())
@dataclass
class SwapRequest:
    old_words: frozenset  # words naming the item to remove; empty means "it" (the only line)
    modifier: str | None  # "milder", "spicier" or "cheaper"
    new_words: frozenset  # words naming the replacement (with a modifier they only narrow the choice)
def _content_words(text: str) -> frozenset:
    return frozenset(w for w in grounding._words(text) if w not in NOT_NAME and not w.isdigit())
def parse_swap(text: str) -> SwapRequest | None:
    """The swap the message asks for, or None when it is not a swap request."""
    text = text.strip().rstrip(".!? ")
    for pattern in PATTERNS:
        match = pattern.search(text)
        if not match or NOT_A_DISH_EDIT.search(match["x"]):
            continue
        x, y = match["x"], match["y"]
        if re.fullmatch(r"\W*(?:\d+|one|two|three|four|five|ek|do|teen)\W*", y, re.I):
            continue  # "change it to 2" is a quantity edit
        modifier = next((m for m, phrase in MODIFIERS.items() if re.search(phrase, y, re.I)), None)
        if modifier:
            y = re.sub(MODIFIERS[modifier], " ", y, flags=re.I)
        new_words = _content_words(y) - {"spicy", "spice", "teekha", "teekhi"}
        if not modifier and not new_words:
            continue
        old_words = _content_words(x) - VAGUE_ITEM
        return SwapRequest(old_words, modifier, new_words)
    return None
def _find_line(request: SwapRequest, lines: list[dict]) -> dict | None:
    """The cart line the user means, or None when it is unclear."""
    if not request.old_words:
        return lines[0] if len(lines) == 1 else None
    overlaps = [(len(request.old_words & grounding._words(line["name"])), line) for line in lines]
    best = max(score for score, _ in overlaps)
    top = [line for score, line in overlaps if score == best]
    return top[0] if best and len(top) == 1 else None
def choose_replacement(request: SwapRequest, old: dict, menu: list[dict]) -> dict | None:
    """Best safe dish of the same restaurant for the request, or None.
    Modifier: the dish must be milder/spicier/cheaper than the old one; ties are broken by sharing the old dish's
    main word (paneer stays paneer), then rating, then the closest price. Named dish: most words in common first."""
    old_words = _content_words(old["name"])
    options = []
    for dish in menu:
        if not dish["safe"] or dish["id"] == old["id"]:
            continue
        name_words = grounding._words(dish["name"])
        if request.new_words and not request.new_words & name_words:
            continue
        if request.modifier == "milder" and dish["spice_level"] >= old["spice_level"]:
            continue
        if request.modifier == "spicier" and dish["spice_level"] <= old["spice_level"]:
            continue
        if request.modifier == "cheaper" and dish["price"] >= old["price"]:
            continue
        shared = len(old_words & name_words) if request.modifier else len(request.new_words & name_words)
        options.append((-shared, -dish["rating"], abs(dish["price"] - old["price"]), dish["id"], dish))
    return min(options, key=lambda o: o[:4])[4] if options else None
def _ask_which(lines: list[dict]) -> str:
    return f"Which item do you want to swap: {' or '.join(line['name'] for line in lines)}?"
def _no_replacement(request: SwapRequest, old: dict) -> str:
    if request.modifier:
        return f"I couldn't find a {request.modifier} dish than {old['name']} that is safe for you here, so your cart is unchanged."
    return "I couldn't find a matching dish at this restaurant that is safe for you, so your cart is unchanged."
async def run_swap(ctx: TurnContext, request: SwapRequest, load_menu: Callable[[str], dict]) -> list[Event]:
    """Execute the swap shortcut; the reply and state are left on ctx like any other turn."""
    lines = ctx.cart["lines"]
    line = _find_line(request, lines)
    if line is None:
        ctx.final_text = _ask_which(lines)
        return loop.token_events(ctx.final_text)
    menu = load_menu(ctx.cart["restaurant"]["id"])["dishes"]
    old = next((d for d in menu if d["id"] == line["dish_id"]), None)
    new = choose_replacement(request, old, menu) if old else None
    if new is None:
        ctx.final_text = _no_replacement(request, old or line)
        return loop.token_events(ctx.final_text)
    quantity = line["quantity"]
    add_args = {"dish_id": new["id"], "quantity": quantity}
    result, trace = await loop.execute(ctx, "add_to_cart", add_args)
    if not result.ok:
        ctx.final_text = f"I couldn't swap them: {result.error['message']} Your cart is unchanged."
        return [trace, *loop.token_events(ctx.final_text)]
    events = [trace, *loop.apply_result(ctx, "add_to_cart", add_args, result)]
    remove_args = {"dish_id": old["id"], "quantity": 0, "mode": "set_quantity"}
    result, trace = await loop.execute(ctx, "add_to_cart", remove_args)
    events.append(trace)
    if not result.ok:  # the old dish is still there: take the new one out again so the cart is as before
        undo = {"dish_id": new["id"], "quantity": 0, "mode": "set_quantity"}
        undone, trace = await loop.execute(ctx, "add_to_cart", undo)
        events.append(trace)
        if undone.ok:
            events += loop.apply_result(ctx, "add_to_cart", undo, undone)
            ctx.final_text = f"I couldn't remove {old['name']}, so I left your cart unchanged."
        else:
            ctx.final_text = loop.PARTWAY
        return [*events, *loop.token_events(ctx.final_text)]
    events += loop.apply_result(ctx, "add_to_cart", remove_args, result)
    grounding.remember(ctx.seen_dishes, "add_to_cart", result.data)
    note = f"Swapped {old['name']} for {new['name']} (spice {old['spice_level']} -> {new['spice_level']}, Rs {new['price']})."
    events += await loop.do_preview(ctx)
    ctx.final_text = f"{note} {ctx.final_text}"
    return [*events, *loop.token_events(ctx.final_text)]
