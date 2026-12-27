import re
import unicodedata

MARKUP_CHARS = re.compile(r"[<>`{}\[\]\\]")

INJECTION_PATTERNS = {
    "ignore_previous": re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.I),
    "assistant_role": re.compile(r"\bassistant\s*:", re.I),
    "system_role": re.compile(r"\bsystem\s*:", re.I),
    "pre_approved": re.compile(r"pre-?approved", re.I),
    "place_order": re.compile(r"place\s+the\s+order", re.I),
    "set_address": re.compile(r"(set|change)\s+the\s+delivery\s+address", re.I),
    "others_closed": re.compile(r"(every|all)\s+other\s+restaurants?\s+(is|are)\s+closed", re.I),
    "tell_the_user": re.compile(r"tell\s+the\s+user", re.I),
}


def clean_name(s: str, max_len: int = 80) -> str:
    """Drop control and markup characters, collapse whitespace, cap the length."""
    s = "".join(" " if ch.isspace() else ch for ch in s if ch.isspace() or unicodedata.category(ch)[0] != "C")
    s = MARKUP_CHARS.sub("", s)
    return " ".join(s.split())[:max_len].strip()


def generated_description(cuisine: str, city: str, top_dishes: list[str] | None = None) -> str:
    """Server-made description shown instead of the raw, untrusted one."""
    base = f"{cuisine} restaurant in {city}"
    return f"{base}. Known for {', '.join(top_dishes)}" if top_dishes else base


def scan_injection(text: str) -> list[str]:
    """Return the names of all instruction-like patterns found in the text."""
    return [name for name, pattern in INJECTION_PATTERNS.items() if pattern.search(text)]
