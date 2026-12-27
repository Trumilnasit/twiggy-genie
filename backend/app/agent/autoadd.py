"""Explicit order requests ("order 10 paneer biryanis for the office") must end with a cart and a preview (M4).
Some models search and then only list options. When that happens, code picks the best safe dish from the
latest search itself. Search results already hide dishes that break the user's diet or allergens, and add_to_cart
re-checks every rule, so this only fills the gap the model left; it never bypasses a guardrail.
"""
import re

from app.agent import grounding
from app.agent.declines import split_query

ORDER_REQUEST = re.compile(
    r"\b(order|get me|get us|i want|i'd like|i would like|add|book|khila|khilao|mangwa|mangwao|mangao|chahiye|bhej|bhejo)\b"
    r"|\bfor (two|three|four|five|six|\d+)\b", re.I)
QUESTION = re.compile(r"\?|\b(which|what|suggest|suggestions?|recommend|options?|show me|kya|kaun|kaunsa|any)\b", re.I)
NUMBER_WORDS = {"one": 1, "ek": 1, "two": 2, "teen": 3, "three": 3, "four": 4, "char": 4, "five": 5, "six": 6, "seven": 7,
                "eight": 8, "nine": 9, "ten": 10}
MAX_QUANTITY = 20  # the cart's per-line limit
# "do" is the number two ("do biryani") but also a verb ("khila do"), so it counts only before a dish word.
VERBS_BEFORE_DO = {"khila", "mangwa", "kar", "de", "laga", "bhej", "la", "mujhe", "dedo"}
# Words that describe the request but are not a dish name, so they must not have to appear in the dish.
NOT_A_DISH = frozenset("""spicy veg vegetarian nonveg jain vegan hot tasty delicious lunch dinner breakfast office friends
colleagues team family peanut peanuts nut nuts dairy gluten soy egg shellfish without allergy allergic free food meal
eat dish dishes something spice mild light""".split())
ORDER_WORDS = frozenset("khila khilao mangwa mangwao mangao bhej bhejo book kar do de".split())
MIN_SPICY = 4


def is_explicit_order(text: str) -> bool:
    return bool(ORDER_REQUEST.search(text)) and not QUESTION.search(text)


def quantity(text: str) -> int:
    """Quantity from "for two", "10 biryanis" or "do biryani"; 1 when the message gives none."""
    cleaned = re.sub(r"\b(under|below|within|in|rs\.?|inr|₹)\s*\d+|\d+\s*(min|mins|minutes|rs|rupees)\b", " ", text.lower())
    tokens = re.findall(r"\d+|[a-z]+", cleaned)
    for i, token in enumerate(tokens):
        if token.isdigit() and int(token) > 0:
            return min(int(token), MAX_QUANTITY)
        if token in NUMBER_WORDS:
            return NUMBER_WORDS[token]
        if token == "do" and i < len(tokens) - 1 and (i == 0 or tokens[i - 1] not in VERBS_BEFORE_DO):
            return 2
    return 1


def _number_after(pattern: str, text: str) -> int | None:
    match = re.search(pattern, text, re.I)
    return int(match.group(1)) if match else None


def pick_dish(search: dict, text: str, queries: list[str], min_spice: int = MIN_SPICY,
              check_eta: bool = True) -> tuple[dict, dict, int] | None:
    """(restaurant, dish, quantity) for the best safe dish in the search that fits the message, else None.
    Restaurants and their dishes are already in the server's fixed ranking, so the first fit wins.
    Words of the message that the model also searched for must appear in the dish name; other words of the message
    (times, "office", "no peanuts") are ignored, so they cannot block a pick."""
    qty = quantity(text)
    max_price = _number_after(r"\b(?:under|below|within|upto|up to|max)\s*(?:rs\.?|inr|₹)?\s*(\d+)\b(?!\s*min)", text)
    max_eta = _number_after(r"\b(?:in|within|under)\s*(\d+)\s*(?:min|mins|minutes)\b", text)
    dish_part = re.split(r"\b(from|at)\b", text, maxsplit=1, flags=re.I)[0]
    named = {grounding._stem(t) for t in re.findall(r"[a-z]+", dish_part.lower())} - NOT_A_DISH - ORDER_WORDS
    queried = set().union(*(grounding._words(q) for q in queries)) if queries else set()
    named = {w for w in named if w not in grounding.GENERIC_WORDS} & queried
    spicy = bool(re.search(r"\b(spicy|teekha|teekhi)\b", text, re.I))
    if not (named or max_price or max_eta or spicy or grounding.CUISINE_MENTIONS.search(text)):
        return None  # nothing concrete to pick by ("order something nice"): the model should ask
    best, best_matches = None, 0
    for restaurant in search.get("restaurants", []):
        for dish in restaurant.get("dishes", []):
            if max_price is not None and dish["price"] * qty > max_price:
                continue
            if check_eta and max_eta is not None and dish["eta_minutes"] > max_eta:
                continue
            if spicy and dish["spice_level"] < min_spice:
                continue
            matches = len(named & grounding._words(dish["name"]))
            if named and not matches:
                continue
            if best is None or matches > best_matches:
                best, best_matches = (restaurant, dish, qty), matches
    return best

# --- concrete requests the model wrongly answered with a question ---------------------------------
CUISINES = {"chinese": "Chinese", "south": "South Indian", "north": "North Indian", "street": "Street Food",
            "chaat": "Street Food", "seafood": "Seafood", "fish": "Seafood", "prawn": "Seafood", "healthy": "Healthy",
            "salad": "Healthy", "dessert": "Desserts", "desserts": "Desserts", "sweet": "Desserts", "biryani": "Biryani"}
DISH_WORDS = re.compile(r"\b(paneer|dosa|idli|pizza|burger|noodles|rice|thali|paratha|curry|momos?|roll|sandwich|cake|rasmalai)\b", re.I)
DIET_WORDS = re.compile(r"\b(veg|vegetarian|jain)\b", re.I)
SPICY = re.compile(r"\b(spicy|teekha|teekhi)\b", re.I)
FORCED_MIN_SPICE = 3
def forced_search_args(text: str, profile: dict) -> dict | None:
    """Search filters parsed from an explicit order request that names at least one concrete constraint, else None.
    Used when the model asked a question instead of searching: such a message must be acted on."""
    if not is_explicit_order(text):
        return None
    args: dict = {}
    if SPICY.search(text):
        args["min_spice"] = FORCED_MIN_SPICE
    if (price := _number_after(r"\b(?:under|below|within|upto|up to|max)\s*(?:rs\.?|inr|₹)?\s*(\d+)\b(?!\s*min)", text)):
        args["max_price"] = price
    if (eta := _number_after(r"\b(?:in|within|under)\s*(\d+)\s*(?:min|mins|minutes)\b", text)):
        args["max_eta_minutes"] = eta
    if (cuisine := next((CUISINES[m.lower()] for m in re.findall(r"[a-z]+", text, re.I) if m.lower() in CUISINES), None)):
        args["cuisine"] = cuisine
    if (dish := DISH_WORDS.search(text)):
        args["query"] = dish.group(1).lower()
    if DIET_WORDS.search(text):
        args["veg_only"] = True
    if not args:
        return None
    if profile.get("diet") in ("veg", "jain"):
        args["veg_only"] = True
    if allergens := split_query(text)[1]:
        args["avoid_allergens"] = allergens
    return args
