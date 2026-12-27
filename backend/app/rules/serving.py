"""Serving temperature of a dish, from its name. Lets code drop "cold" desserts from a "something warm" request."""
import re

# Checked in order: "cold coffee" must win over "coffee".
COLD = ("rasmalai", "kulfi", "ice cream", "icecream", "falooda", "lassi", "shake", "juice", "salad", "raita",
        "cold coffee", "shrikhand", "sorbet", "smoothie", "ice")
HOT = ("soup", "curry", "masala", "biryani", "dal", "sambar", "rasam", "paratha", "dosa", "idli", "tea", "chai",
       "coffee", "noodles", "fried rice", "momo", "tikka", "kebab", "thali", "khichdi", "halwa", "gulab jamun")
WARM_ASK = re.compile(r"\b(warm|hot|garam|cold weather|winter|sardi)\b")
COLD_ASK = re.compile(r"\b(cold|thanda|thandi|thand|cool|cooling|summer|chilled|garmi)\b")


def serving_temp(dish_name: str, cuisine: str = "") -> str:
    """'hot', 'cold' or 'any'. cuisine is accepted for future rules; names decide today."""
    name = dish_name.lower()
    if any(re.search(rf"\b{re.escape(w)}", name) for w in COLD):
        return "cold"
    if any(re.search(rf"\b{re.escape(w)}", name) for w in HOT):
        return "hot"
    return "any"


def wanted_temp(user_text: str) -> str | None:
    """'hot' if the user asks for warm food, 'cold' for cooling food, else None. 'cold weather' means warm food."""
    text = user_text.lower()
    if WARM_ASK.search(text):
        return "hot"
    return "cold" if COLD_ASK.search(text) else None


def drop_wrong_temp(search_data: dict, wanted: str | None) -> None:
    """Remove dishes of the opposite temperature (and restaurants left empty) from a search result, in place."""
    if not wanted:
        return
    opposite = "cold" if wanted == "hot" else "hot"
    kept = []
    for restaurant in search_data["restaurants"]:
        restaurant["dishes"] = [d for d in restaurant["dishes"] if d.get("serving") != opposite]
        if restaurant["dishes"]:
            kept.append(restaurant)
    search_data["restaurants"] = kept
