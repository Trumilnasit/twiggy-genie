"""Tells the user, in code, why a dish they asked for is not offered (so it never depends on the model's wording).

A search names a dish (`query`) and the server reports which of the matching dishes it hid and why (`hidden_reasons`).
If dishes were hidden and none of the dishes still shown has every word of the query, the requested dish is unavailable
for this user, and the reply starts with one fixed sentence.
"""
from app.services.catalogue import dish_words


def decline_note(query: str, data: dict, diet: str | None) -> str | None:
    """The sentence for a declined dish, or None when the request can be served (or nothing was hidden)."""
    words = dish_words(query)
    reasons = data.get("hidden_reasons") or {}
    if not words or not reasons:
        return None
    shown = [d["name"].lower() for r in data["restaurants"] for d in r["dishes"]]
    if any(all(w in name for w in words) for name in shown):
        return None
    allergens = sorted(k.split(":", 1)[1].replace("_", " ") for k in reasons if k.startswith("allergen:"))
    parts = []
    if allergens:
        parts.append(f"contain {' and '.join(allergens)}, which you avoid")
    if any(k.startswith("diet:") for k in reasons):
        parts.append(f"do not fit your {diet} diet")
    return f"I can't add {query.strip()}: the matching dishes {' and '.join(parts)}."
