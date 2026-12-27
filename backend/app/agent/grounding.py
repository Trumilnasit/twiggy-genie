"""Keeps add_to_cart grounded in what the model actually saw and what the user actually asked for.

1. A dish id is accepted only if it appeared in a search, menu or cart result of this conversation.
   A model cannot invent an id or reuse one it half remembers.
2. When the user says "add <dish name>", the chosen dish must share a word with that name. Otherwise the model
   picked a different dish (the "aloo paratha -> Kadai Paneer" bug) and is told to search for the name first.
"""
import re

from app.services.catalogue import FILLER_WORDS

MAX_SEEN = 300  # dish ids remembered per conversation (oldest dropped first)

ADD_INTENT = re.compile(r"\b(add|order|get|want|need|give|have|chahiye|mangao|mangwao|dena)\b", re.I)
# Words that do not name a dish: commands, quantities, cuisines, tastes, seasons, Hinglish fillers.
GENERIC_WORDS = FILLER_WORDS | frozenset("""
add order get give want need like have make put include take another more extra one two three four five six seven
eight nine ten it its that this those these them same again usual cheapest cheap best top first second last other
different new plate plates portion portions piece pieces qty quantity of to in on from at my i id ill you your can
could would pls plz yes cart basket now just also too only thanks thank hi hello hey cuisine restaurant restaurants
place spice mild medium cold sweet sour heavy healthy fresh non egg eggetarian chinese indian south north street seafood
dessert desserts fast quick jaldi winter summer monsoon season weather according suggest suggestion recommend anything
something whatever option options meal snack snacks tonight today tomorrow rs rupees under below within minutes
minute min mins budget price rated rating popular available nearby near less
kuch kuchh koi ek do teen char paanch ke ka ki andar se kam karo kar de dena chahiye mujhe mujhko mere liye khana
khilao bhej bhejo mangao aur bhi wala wali hai ho haan nahi bas sirf teekha teekhi mirchi meetha thoda zyada accha
achha acha badhiya lao laao
""".split())


def _stem(word: str) -> str:
    return word[:-1] if len(word) > 3 and word.endswith("s") else word


def _words(text: str) -> set[str]:
    return {_stem(w) for w in re.findall(r"[a-z]+", text.lower())}


def requested_dish_words(user_text: str) -> set[str]:
    """Words of an add-style request that name a dish; empty when the message does not name one.
    Text after "from" or "at" is a restaurant name and is ignored."""
    if not ADD_INTENT.search(user_text):
        return set()
    dish_part = re.split(r"\b(from|at)\b", user_text, maxsplit=1, flags=re.I)[0]
    tokens = re.findall(r"[a-z]+", dish_part.lower())
    return {_stem(t) for t in tokens if t not in GENERIC_WORDS and _stem(t) not in GENERIC_WORDS}


LAST_SEARCH = "@last_search"  # key holding the restaurant ids of the latest search, in the order shown to the user
def remember(seen: dict[str, str], tool: str, data: dict) -> None:
    """Record dish ids (with names) from a successful search_restaurants, get_menu, view_cart or add_to_cart result.
    Restaurants are kept in the same dict under their own id (R...), so "the second one" and a restaurant's name
    can be resolved later; LAST_SEARCH keeps the order of the latest search."""
    restaurants = []
    if tool == "search_restaurants":
        restaurants = [(r["id"], r["name"]) for r in data.get("restaurants", [])]
        if restaurants:
            seen[LAST_SEARCH] = ",".join(rid for rid, _ in restaurants)
    elif tool in ("view_cart", "add_to_cart") and isinstance(data.get("cart", {}).get("restaurant"), dict):
        restaurant = data["cart"]["restaurant"]
        restaurants = [(restaurant["id"], restaurant["name"])] if restaurant.get("id") and restaurant.get("name") else []
    for restaurant_id, name in restaurants:
        seen.pop(restaurant_id, None)
        seen[restaurant_id] = name
    if tool == "search_restaurants":
        dishes = [d for r in data.get("restaurants", []) for d in r.get("dishes", [])]
        pairs = [(d["id"], d["name"]) for d in dishes]
    elif tool == "get_menu":
        pairs = [(d["id"], d["name"]) for d in data.get("dishes", [])]
    elif tool in ("view_cart", "add_to_cart"):
        pairs = [(line["dish_id"], line["name"]) for line in data.get("cart", {}).get("lines", [])]
    else:
        return
    for dish_id, name in pairs:
        seen.pop(dish_id, None)  # re-insert so recently seen ids are the last to be dropped
        seen[dish_id] = name
    while len(seen) > MAX_SEEN:
        seen.pop(next(iter(seen)))


def _dish_ids(args: dict) -> list[str]:
    ids = [args["dish_id"]] if args.get("dish_id") else []
    return ids + [item["dish_id"] for item in args.get("items") or []]


def check_add(seen: dict[str, str], args: dict, user_text: str, queries: list[str]) -> str | None:
    """Error text for the model when an add_to_cart call is not grounded, else None.
    `queries` are the search queries the model used this turn; a query that overlaps the request counts as the
    request's own spelling (the user types "alu paratha", the model searches "aloo paratha")."""
    if args.get("mode") == "set_quantity":
        return None
    ids = _dish_ids(args)
    for dish_id in ids:
        if dish_id not in seen:
            return (f"Unknown dish id {dish_id}. Search first: call search_restaurants (or get_menu) and use a dish id "
                    "from its result.")
    wanted = requested_dish_words(user_text)
    if not wanted:
        return None
    accepted = set(wanted)
    for query in queries:
        if _words(query) & wanted:
            accepted |= _words(query)
    for dish_id in ids:
        if not _words(seen[dish_id]) & accepted:
            return (f"The user asked for '{' '.join(sorted(wanted))}' but {dish_id} is '{seen[dish_id]}'. Call "
                    "search_restaurants with query set to the requested dish name and add a dish that matches it. If it "
                    "is not on this restaurant's menu, tell the user and offer restaurants that have it. Never replace "
                    "the requested dish with a different one without telling the user.")
    return None


TIME_WORDS = re.compile(r"\b(min|mins|minute|minutes|hour|hours|fast|quick|quickly|jaldi|asap|arrive|arrives|deliver|delivered|eta|soon)\b", re.I)
CUISINE_MENTIONS = re.compile(
    r"\b(chinese|south|north|indian|street|chaat|seafood|fish|prawn|healthy|light|salad|dessert|desserts|sweet|sweets|"
    r"meetha|mithai|biryani|cake|ice cream)\b", re.I)


def drop_unrequested_filters(args: dict, user_text: str) -> dict:
    """Models like to invent a delivery-time or cuisine filter ("soup" -> North Indian, 30 minutes), which empties the
    search. Keep these two only when the user's message actually talks about time or a cuisine."""
    args = dict(args)
    if not TIME_WORDS.search(user_text):
        args.pop("max_eta_minutes", None)
    if not CUISINE_MENTIONS.search(user_text):
        args.pop("cuisine", None)
    return args
