"""Preference memory: the user's usual restaurant and dish, from their own delivered orders only."""
from sqlalchemy.orm import Session
from app.clock import Clock, get_clock
from app.models import Dish, Restaurant, User
from app.rules import lifecycle
from app.rules.guardrails import check_dish
from app.rules.sanitizer import clean_name
from app.services.orders import _prepare, _user_orders


def _best(totals: dict) -> str | None:
    """Key with the highest count, then the most recent order, then the lowest id."""
    if not totals:
        return None
    return min(totals, key=lambda k: (-totals[k][0], -totals[k][1], k))


def top_preferences(session: Session, user: User, clock: Clock | None = None) -> dict:
    now = (clock or get_clock()).now()
    restaurants: dict[str, tuple[int, float]] = {}  # id -> (orders, latest placed timestamp)
    dishes: dict[str, tuple[int, float]] = {}  # id -> (quantity, latest placed timestamp)
    for order in _user_orders(session, user):  # only this user's orders
        if lifecycle.derive_status(_prepare(order), now) != "DELIVERED":
            continue
        placed = order.placed_at.timestamp()
        count, latest = restaurants.get(order.restaurant_id, (0, 0.0))
        restaurants[order.restaurant_id] = (count + 1, max(latest, placed))
        for item in order.items:
            qty, latest = dishes.get(item.dish_id, (0, 0.0))
            dishes[item.dish_id] = (qty + item.quantity, max(latest, placed))

    restaurant_id, dish_id = _best(restaurants), _best(dishes)
    restaurant = dish = None
    if restaurant_id:
        row = session.get(Restaurant, restaurant_id)
        restaurant = {
            "id": restaurant_id,
            "name": clean_name(row.name) if row else "",
            "orders": restaurants[restaurant_id][0],
        }
    if dish_id:
        row = session.get(Dish, dish_id)
        dish = {
            "id": dish_id,
            "name": clean_name(row.name) if row else "",
            "times": dishes[dish_id][0],
            "restaurant_id": row.restaurant_id if row else None,
        }
    return {"restaurant": restaurant, "dish": dish}


def usual_suggestion(session: Session, user: User, clock: Clock | None = None) -> dict | None:
    """The usual dish, only if it is still safe for the CURRENT profile and its restaurant is open."""
    top = top_preferences(session, user, clock)
    if not top["dish"]:
        return None
    dish_row = session.get(Dish, top["dish"]["id"])
    restaurant_row = session.get(Restaurant, dish_row.restaurant_id) if dish_row else None
    if dish_row is None or restaurant_row is None or not restaurant_row.is_open:
        return None
    if check_dish(user.diet, user.allergens or [], dish_row):
        return None
    restaurant = {"id": restaurant_row.id, "name": clean_name(restaurant_row.name)}
    return {
        "restaurant": restaurant,
        "dish": {"id": dish_row.id, "name": top["dish"]["name"]},
        "safe": True,
        "message": f"Your usual: {top['dish']['name']} from {restaurant['name']}?",
    }


def preference_hint(session: Session, user: User, clock: Clock | None = None) -> str:
    """One line for the agent's system prompt, or "" when there is nothing safe to suggest."""
    suggestion = usual_suggestion(session, user, clock)
    if not suggestion:
        return ""
    return f"User's usual: {suggestion['dish']['name']} (dish_id {suggestion['dish']['id']}) from {suggestion['restaurant']['name']}."
