"""Pure safety rules. Decisions use only veg_type, jain_friendly and allergens, never dish names."""

import re
from dataclasses import dataclass

ALLOWED_ALLERGENS = {"dairy", "gluten", "soy", "peanut", "tree_nut", "egg", "shellfish"}
DIETS = ("veg", "eggetarian", "nonveg", "jain")
HIGH_VALUE_THRESHOLD = 2000

_SYNONYMS = {
    "peanuts": "peanut", "groundnut": "peanut", "groundnuts": "peanut",
    "milk": "dairy", "lactose": "dairy",
    "wheat": "gluten",
    "prawn": "shellfish", "prawns": "shellfish", "shrimp": "shellfish",
    "eggs": "egg",
    "nuts": "tree_nut", "tree nut": "tree_nut", "tree nuts": "tree_nut",
    "treenut": "tree_nut", "tree-nut": "tree_nut", "tree_nuts": "tree_nut",
    "soya": "soy",
}

_DIET_OK = {
    "veg": lambda d: d.veg_type == "veg",
    "eggetarian": lambda d: d.veg_type in {"veg", "egg"},
    "nonveg": lambda d: True,
    "jain": lambda d: bool(d.jain_friendly),
}


@dataclass(frozen=True)
class Violation:
    code: str  # ALLERGEN_CONFLICT or DIET_CONFLICT
    detail: str


def normalize_allergen(raw: str) -> str:
    key = re.sub(r"\s+", " ", str(raw).strip().lower())
    key = _SYNONYMS.get(key, key)
    if key not in ALLOWED_ALLERGENS:
        raise ValueError(f"Unknown allergen: {raw!r}")
    return key


def normalize_allergens(items) -> list[str]:
    return sorted({normalize_allergen(i) for i in items})


def check_dish(diet: str, allergens, dish) -> list[Violation]:
    violations = [
        Violation("ALLERGEN_CONFLICT", a) for a in sorted(set(allergens) & set(dish.allergens))
    ]
    if not _DIET_OK[diet](dish):
        violations.append(Violation("DIET_CONFLICT", diet))
    return violations


def _limit(budget, max_total):
    return budget if max_total is None else min(budget, max_total)


def warnings(total, budget, max_total=None) -> list[str]:
    out = []
    if total > _limit(budget, max_total):
        out.append("OVER_BUDGET")
    if total > HIGH_VALUE_THRESHOLD:
        out.append("HIGH_VALUE")
    return out


def over_budget_difference(total, budget, max_total=None) -> int:
    """Rupees above the stricter of the profile budget and the request-level max_total."""
    return max(0, int(total - _limit(budget, max_total)))


def violation_message(v: Violation) -> str:
    if v.code == "ALLERGEN_CONFLICT":
        return f"Contains {v.detail}, based on the restaurant's listed allergens."
    return f"Does not fit your {v.detail} diet."
