"""Starting a group order from the chat. Handled inside the agent (like request_cancel), not as an MCP tool:
the eight MCP tools stay exactly as the brief lists them. The group itself is created by services.group_orders,
so every group rule (open restaurant, delivery radius, one live group per host) applies unchanged.
"""
import re
from difflib import get_close_matches
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.config import get_settings
from app.errors import RuleError
from app.agent.grounding import LAST_SEARCH
from app.models import Dish, Restaurant, User
from app.rules.sanitizer import clean_name
from app.services import group_orders
from app.services.cart import get_cart
REPLY = ("Here's your group order link for {restaurant}. Share it with friends: they sign in, add their own food, "
         "and everyone's allergies are respected. You'll check out once for everyone.")
# Clear "start or share a group order" requests, English and Hinglish. Anything vaguer goes to the model.
_GROUPS = ("friends?|colleagues?|coworkers?|team|family|roommates?|everyone|office|group|others|"
           "dost(?:on|o)?|doston|saathi(?:yon)?")
WANTS_GROUP = re.compile(
    r"\bgroup\s+order\b"
    r"|\border\s+(?:together\s+)?with\s+(?:my\s+|some\s+|the\s+)?(?:" + _GROUPS + r")\b"
    r"|\b(?:share|send)\b.{0,20}\b(?:cart|basket|order)\b.{0,30}\b(?:" + _GROUPS + r")\b"
    r"|\bshare\b.{0,15}\b(?:cart|basket)\b"
    r"|\b(?:cart|basket)\b.{0,15}\bshare\b"
    r"|\bdost(?:on|o)?\s+(?:ke\s+)?(?:saath|sath)\b"
    r"|\b(?:friends?|colleagues?|team)\s+(?:ke\s+)?(?:saath|sath)\b", re.I)
def wants_group_order(text: str) -> bool:
    return bool(WANTS_GROUP.search(text))
# "create a sharable link for Royal Co 19", "group order at Meghana's": the restaurant is named in the message.
LINK_FOR = re.compile(
    r"\b(?:(?:shar(?:e)?able|share|group|invite)\s+(?:order\s+)?link|group\s+order)\s+(?:for|from|at|of|in)\s+(?:the\s+)?"
    r"(?P<name>.+?)\s*[.!?]*$", re.I)
_ONLY_PEOPLE = re.compile(r"(?:my\s+|the\s+)?(?:" + _GROUPS + r")", re.I)
ORDINALS = {"first": 1, "1st": 1, "pehla": 1, "pehli": 1, "pahla": 1, "second": 2, "2nd": 2, "doosra": 2, "dusra": 2,
            "doosri": 2, "third": 3, "3rd": 3, "teesra": 3, "teesri": 3, "fourth": 4, "4th": 4, "chautha": 4,
            "fifth": 5, "5th": 5, "paanchva": 5}
NUMBERED = re.compile(r"\b(?:number|no\.?|#)\s*(\d)\b", re.I)
NAME_CUTOFF = 0.8
def link_target(text: str) -> str | None:
    """The restaurant phrase of a "share link for <restaurant>" message, or None (people or no name given)."""
    match = LINK_FOR.search(text.strip())
    if not match:
        return None
    name = re.sub(r"\s+restaurant$", "", match["name"].strip(), flags=re.I).strip()
    return None if not name or _ONLY_PEOPLE.fullmatch(name) else name
def _ordinal(phrase: str) -> int | None:
    if numbered := NUMBERED.search(phrase):
        return int(numbered[1])
    return next((ORDINALS[w] for w in re.findall(r"[a-z0-9]+", phrase.lower()) if w in ORDINALS), None)
def _match_name(phrase: str, names: dict[str, str]) -> str | None:
    """Restaurant id whose name is the phrase, appears inside it ("Royal Co 19 chinese"), or is very close to it."""
    text = re.sub(r"\s+", " ", phrase.lower()).strip()
    by_lower = {name.lower(): rid for rid, name in names.items()}
    if text in by_lower:
        return by_lower[text]
    inside = [n for n in by_lower if len(n) >= 4 and n in text]
    if inside:
        return by_lower[max(inside, key=len)]
    close = get_close_matches(text, list(by_lower), n=1, cutoff=NAME_CUTOFF)
    return by_lower[close[0]] if close else None
def _open_names(db: Session, user: User) -> dict[str, str]:
    rows = db.execute(select(Restaurant.id, Restaurant.name).where(
        Restaurant.city == user.city, Restaurant.is_open.is_(True)).order_by(Restaurant.id))
    return {rid: clean_name(name) for rid, name in rows}
def resolve_restaurant(db: Session, user: User, seen: dict[str, str], phrase: str) -> str | None:
    """Restaurant id for what the user said: (1) a restaurant from this conversation, (2) any open restaurant in the
    user's city, (3) "the second one" / "number 2" counted in the latest search result."""
    shown = {k: v for k, v in seen.items() if re.fullmatch(r"R\d+", k)}
    if found := _match_name(phrase, shown) or _match_name(phrase, _open_names(db, user)):
        return found
    position, latest = _ordinal(phrase), [r for r in seen.get(LAST_SEARCH, "").split(",") if r]
    return latest[position - 1] if position and position <= len(latest) else None
def _not_found(db: Session, user: User, phrase: str) -> RuleError:
    names = list(_open_names(db, user).values())
    options = get_close_matches(phrase, names, n=3, cutoff=0.3) or names[:3]
    return RuleError("NOT_FOUND", f"I couldn't find a restaurant called {phrase!r}. Did you mean {', '.join(options)}?",
                     {"options": options}, "Ask the user which of these restaurants, in one question.")
def start_for_chat(db: Session, user: User, restaurant_id: str | None, seen_dishes: dict[str, str],
                   restaurant_name: str | None = None, user_text: str = "") -> dict:
    """Start (or reopen) the host's group and return what the chat shows. Raises RuleError with a hint on failure.
    The restaurant comes from, in order: a restaurant id the conversation has seen, the name the user gave,
    "the second one" style references (the model's wording or the user's own message), and finally the cart."""
    db.expire_all()  # the cart was changed through MCP in other sessions
    cart_restaurant = get_cart(db, user).restaurant_id
    if restaurant_id:
        seen = set(db.scalars(select(Dish.restaurant_id).where(Dish.id.in_(list(seen_dishes))))) | set(seen_dishes)
        if restaurant_id not in seen:
            raise RuleError("NOT_FOUND", f"Restaurant {restaurant_id!r} has not come up in this conversation.",
                            {}, "Search for it first, or ask the user which restaurant.")
    elif phrase := restaurant_name or (None if cart_restaurant else user_text):
        if not (restaurant_id := resolve_restaurant(db, user, seen_dishes, phrase)):
            raise _not_found(db, user, phrase)
    elif not (restaurant_id := cart_restaurant):
        raise RuleError("VALIDATION_ERROR", "There is no restaurant to start a group order for yet.", {},
                        "Call ask_clarification once to ask which restaurant the group should order from.")
    group = group_orders.start_group(db, user, restaurant_id)
    path = group["share_url"]
    base = get_settings().app_base_url.rstrip("/")
    return {"group_id": group["id"], "share_url": f"{base}{path}" if base else path, "share_path": path,
            "restaurant": group["restaurant"]["name"], "expires_at": group["expires_at"]}
