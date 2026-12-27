"""Tells the user, in code, why a dish they asked for is not offered (so it never depends on the model's wording).

A search names a dish (`query`) and the server reports which of the matching dishes it hid and why (`hidden_reasons`).
If dishes were hidden and none of the dishes still shown has every word of the query, the requested dish is unavailable
for this user, and the reply starts with one fixed sentence.
"""
import re
from app.rules.guardrails import normalize_allergen
from app.services.catalogue import dish_words

NEGATIONS = frozenset({"no", "without", "avoid", "free", "non", "tree"})


def allergen_of(word: str) -> str | None:
    """The allergen token a single word names (peanut, peanuts, prawns ...), else None."""
    for form in (word, word.rstrip("s")):
        try:
            return normalize_allergen(form)
        except ValueError:
            continue
    return None


def split_query(query: str) -> tuple[list[str], list[str]]:
    """(dish words, allergens) of a model-written search query.
    An allergen word is taken out when a negation precedes it ("spicy no peanuts") or when no dish word remains
    ("peanuts"); "egg fried rice" stays a dish name. Negation words are always dropped."""
    tokens, negated, flagged = re.findall(r"[a-z_-]+", query.lower()), False, []
    for token in tokens:  # flagged: (token, allergen or None, preceded by a negation)
        negated = negated or token in NEGATIONS
        flagged.append((token, None if token in NEGATIONS else allergen_of(token), negated))
    dish_left = bool(dish_words(" ".join(t for t, a, _ in flagged if a is None and t not in NEGATIONS)))
    drop_allergens = lambda a, neg: a is not None and (neg or not dish_left)
    kept = [t for t, a, neg in flagged if t not in NEGATIONS and not drop_allergens(a, neg)]
    return kept, sorted({a for _, a, neg in flagged if drop_allergens(a, neg)})


def clean_search_args(args: dict) -> dict:
    """Search args whose query has no allergen or negation words; those allergens go to avoid_allergens."""
    if not isinstance(args.get("query"), str):
        return args
    words, allergens = split_query(args["query"])
    cleaned = {k: v for k, v in args.items() if k != "query"}
    if " ".join(words).strip():
        cleaned["query"] = " ".join(words)
    if allergens:
        cleaned["avoid_allergens"] = sorted({*(a for a in args.get("avoid_allergens") or [] if isinstance(a, str)), *allergens})
    return cleaned


def decline_note(query: str, data: dict, diet: str | None) -> str | None:
    """The sentence for a declined dish, or None when the request can be served (or nothing was hidden)."""
    words, _ = split_query(query)
    words = dish_words(" ".join(words))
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
    return f"I can't add {' '.join(words)}: the matching dishes {' and '.join(parts)}."
