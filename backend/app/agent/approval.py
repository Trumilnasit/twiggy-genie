"""Rule-based approval detection. The model never decides whether the user said yes.

A message counts only if, after normalising, it is exactly one phrase from the lists
below. Any extra word ("yes but make it two") makes it neither approval nor refusal.
"""

import re

AFFIRMATIVES = frozenset({
    "yes", "y", "yeah", "yep", "ok", "okay", "sure", "confirm", "confirmed",
    "place it", "place order", "place the order", "go ahead", "do it", "order it",
    "yes please", "please place it",
    # Hinglish
    "haan", "ha", "han", "haan ji", "ji haan", "kar do", "karo", "theek hai", "thik hai", "haan kar do",
    "order kar do", "haan order kar do", "haan karo", "chalega", "haan chalega", "bilkul", "ji bilkul",
})

NEGATIVES = frozenset({
    "no", "nope", "nah", "cancel", "stop", "not now", "leave it",
    # Hinglish
    "nahi", "nahin", "nahi chahiye", "nahi karna", "mat karo", "rehne do", "cancel karo", "order cancel karo",
})


def normalize(text: str) -> str:
    """Lowercase, drop everything except letters, digits and spaces, collapse spaces."""
    text = re.sub(r"[^\w\s]|_", "", text.lower())
    return " ".join(text.split())


def is_pure_affirmative(text: str) -> bool:
    return normalize(text) in AFFIRMATIVES


def is_pure_negative(text: str) -> bool:
    return normalize(text) in NEGATIVES
